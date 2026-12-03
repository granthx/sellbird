"""Hardware awareness and local model recommendation engine.

Detects RAM, CPU, and GPU (NVIDIA, AMD, Intel Arc / integrated, Apple Silicon,
or CPU-only) without assuming a dedicated GPU is present. Recommends both a
Standard configuration for ordinary laptops and a High-Performance configuration
for machines with higher RAM/GPU capacity.
"""

from __future__ import annotations

import os
import platform
import shutil
import subprocess
from dataclasses import asdict, dataclass, field
from typing import Any

import psutil


@dataclass(frozen=True)
class ModelSpec:
    tag: str
    display_name: str
    parameter_size: str
    license: str
    license_url: str
    min_ram_gb: int
    recommended_vram_gb: int
    approx_disk_gb: float
    num_ctx: int
    profile: str  # "standard" | "high_performance"
    notes: str


MODEL_CATALOG: dict[str, ModelSpec] = {
    "qwen3:1.7b": ModelSpec(
        tag="qwen3:1.7b",
        display_name="Qwen3 1.7B (Standard Light)",
        parameter_size="1.7B (Q4_K_M)",
        license="Apache-2.0",
        license_url="https://huggingface.co/Qwen/Qwen3-1.7B",
        min_ram_gb=8,
        recommended_vram_gb=0,
        approx_disk_gb=1.4,
        num_ctx=4096,
        profile="standard",
        notes="Ultra-fast CPU-only model for ordinary 8-12 GB laptops.",
    ),
    "qwen3:4b": ModelSpec(
        tag="qwen3:4b",
        display_name="Qwen3 4B (Standard Laptop Default)",
        parameter_size="4B (Q4_K_M)",
        license="Apache-2.0",
        license_url="https://huggingface.co/Qwen/Qwen3-4B",
        min_ram_gb=12,
        recommended_vram_gb=0,
        approx_disk_gb=2.6,
        num_ctx=4096,
        profile="standard",
        notes="Best balance of speed and structured JSON quality on CPU laptops.",
    ),
    "qwen3:8b": ModelSpec(
        tag="qwen3:8b",
        display_name="Qwen3 8B (High-Performance Default)",
        parameter_size="8B (Q4_K_M)",
        license="Apache-2.0",
        license_url="https://huggingface.co/Qwen/Qwen3-8B",
        min_ram_gb=24,
        recommended_vram_gb=8,
        approx_disk_gb=5.2,
        num_ctx=8192,
        profile="high_performance",
        notes="Strong reasoning & personalised copywriting for 24-32 GB RAM or >=8 GB GPU.",
    ),
    "qwen3:14b": ModelSpec(
        tag="qwen3:14b",
        display_name="Qwen3 14B (High-Performance Max Quality)",
        parameter_size="14B (Q4_K_M)",
        license="Apache-2.0",
        license_url="https://huggingface.co/Qwen/Qwen3-14B",
        min_ram_gb=32,
        recommended_vram_gb=12,
        approx_disk_gb=9.3,
        num_ctx=8192,
        profile="high_performance",
        notes="Maximum local quality for workstations with >=32 GB RAM or >=12 GB VRAM.",
    ),
}

CONFIGURATION_PROFILES: dict[str, dict[str, Any]] = {
    "standard": {
        "name": "Standard Laptop Configuration",
        "description": (
            "Designed for ordinary laptops (8-16 GB RAM, CPU-only or integrated GPU). "
            "Uses compact Qwen3 models with conservative context length and sequential "
            "execution to stay responsive without a dedicated GPU."
        ),
        "default_model": "qwen3:4b",
        "light_fallback_model": "qwen3:1.7b",
        "num_ctx": 4096,
        "temperature": 0.2,
        "max_concurrency": 1,
        "think_mode": False,
        "embedding_model": "sentence-transformers/all-MiniLM-L6-v2",
    },
    "high_performance": {
        "name": "High-Performance Configuration",
        "description": (
            "Designed for high-RAM machines (>=24 GB RAM) or systems with a dedicated "
            "GPU (>=8 GB VRAM). Enables larger Qwen3 models (8B / 14B) with wider "
            "context windows for richer multi-document prospect synthesis."
        ),
        "default_model": "qwen3:8b",
        "max_quality_model": "qwen3:14b",
        "num_ctx": 8192,
        "temperature": 0.25,
        "max_concurrency": 2,
        "think_mode": False,
        "embedding_model": "sentence-transformers/all-MiniLM-L6-v2",
    },
}


@dataclass
class GPUInfo:
    name: str
    vendor: str
    vram_gb: float | None = None
    is_dedicated: bool = False
    backend: str = "cpu"


@dataclass
class HardwareReport:
    os_name: str
    architecture: str
    cpu_model: str
    cpu_physical_cores: int
    cpu_logical_cores: int
    ram_total_gb: float
    ram_available_gb: float
    disk_free_gb: float
    gpus: list[GPUInfo] = field(default_factory=list)
    has_dedicated_gpu: bool = False
    acceleration_mode: str = "cpu_only"
    recommended_profile: str = "standard"
    recommended_model: str = "qwen3:4b"
    alternative_models: list[str] = field(default_factory=list)
    recommendation_reason: str = ""
    profiles: dict[str, dict[str, Any]] = field(default_factory=dict)
    model_catalog: dict[str, dict[str, Any]] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _run_probe(cmd: list[str], timeout: float = 4.0) -> str:
    try:
        res = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
        if res.returncode == 0:
            return res.stdout.strip()
    except Exception:
        pass
    return ""


def _detect_cpu_model() -> str:
    sys_name = platform.system()
    if sys_name == "Windows":
        out = _run_probe(
            [
                "powershell",
                "-NoProfile",
                "-Command",
                "(Get-CimInstance Win32_Processor | Select-Object -First 1 -ExpandProperty Name)",
            ]
        )
        if out:
            return out.strip()
    elif sys_name == "Darwin":
        out = _run_probe(["sysctl", "-n", "machdep.cpu.brand_string"])
        if out:
            return out.strip()
    elif sys_name == "Linux":
        try:
            with open("/proc/cpuinfo", encoding="utf-8", errors="ignore") as f:
                for line in f:
                    if line.lower().startswith("model name"):
                        return line.split(":", 1)[1].strip()
        except OSError:
            pass
    return platform.processor() or "Unknown CPU"


def _detect_gpus() -> list[GPUInfo]:
    gpus: list[GPUInfo] = []

    # 1. NVIDIA CUDA via nvidia-smi
    if shutil.which("nvidia-smi"):
        out = _run_probe(
            [
                "nvidia-smi",
                "--query-gpu=name,memory.total",
                "--format=csv,noheader,nounits",
            ]
        )
        for line in out.splitlines():
            parts = [p.strip() for p in line.split(",")]
            if len(parts) >= 2:
                try:
                    vram_gb = round(float(parts[1]) / 1024.0, 2)
                except ValueError:
                    vram_gb = None
                gpus.append(
                    GPUInfo(
                        name=parts[0],
                        vendor="NVIDIA",
                        vram_gb=vram_gb,
                        is_dedicated=True,
                        backend="cuda",
                    )
                )

    # 2. Windows WMI fallback (catches Intel Arc, AMD Radeon, integrated GPUs)
    if not gpus and platform.system() == "Windows":
        out = _run_probe(
            [
                "powershell",
                "-NoProfile",
                "-Command",
                "Get-CimInstance Win32_VideoController | ForEach-Object { \"$($_.Name)|$($_.AdapterRAM)\" }",
            ]
        )
        for line in out.splitlines():
            if "|" not in line:
                continue
            name, raw_ram = line.split("|", 1)
            name = name.strip()
            if not name or "microsoft basic" in name.lower() or "virtual" in name.lower():
                continue
            lower = name.lower()
            vendor = (
                "NVIDIA"
                if "nvidia" in lower
                else "AMD"
                if ("amd" in lower or "radeon" in lower)
                else "Intel"
                if "intel" in lower
                else "Other"
            )
            # Integrated GPUs (Intel Iris/UHD/Arc 1xxT integrated, Radeon Graphics) share system RAM
            is_integrated = any(
                k in lower
                for k in (
                    "uhd",
                    "iris",
                    "integrated",
                    "arc(tm) 1",
                    "arc 1",
                    "radeon(tm) graphics",
                )
            )
            is_dedicated = not is_integrated and vendor in ("NVIDIA", "AMD")
            vram_gb = None
            try:
                ram_bytes = int(raw_ram.strip())
                if ram_bytes > 0:
                    vram_gb = round(ram_bytes / (1024**3), 2)
            except ValueError:
                pass
            gpus.append(
                GPUInfo(
                    name=name,
                    vendor=vendor,
                    vram_gb=vram_gb,
                    is_dedicated=is_dedicated,
                    backend="cuda" if vendor == "NVIDIA" else "igpu_or_cpu",
                )
            )

    # 3. Apple Silicon unified memory
    if not gpus and platform.system() == "Darwin" and platform.machine() == "arm64":
        gpus.append(
            GPUInfo(
                name="Apple Silicon Unified GPU (Metal)",
                vendor="Apple",
                vram_gb=None,
                is_dedicated=False,
                backend="metal",
            )
        )

    return gpus


def recommend_for_specs(
    ram_total_gb: float,
    cpu_logical_cores: int,
    gpus: list[GPUInfo],
) -> tuple[str, str, list[str], str]:
    """Pure recommendation function (easy to unit-test across hardware tiers)."""
    dedicated = [g for g in gpus if g.is_dedicated]
    max_vram = max((g.vram_gb or 0.0 for g in dedicated), default=0.0)

    if max_vram >= 12.0 or (ram_total_gb >= 32.0 and max_vram >= 8.0):
        return (
            "high_performance",
            "qwen3:8b",
            ["qwen3:14b", "qwen3:4b"],
            f"Detected {ram_total_gb:.1f} GB RAM and dedicated GPU ({max_vram:.1f} GB VRAM). "
            "Recommending High-Performance profile with Qwen3 8B (Qwen3 14B also supported).",
        )

    if ram_total_gb >= 24.0 or max_vram >= 8.0:
        gpu_note = (
            f"dedicated GPU ({max_vram:.1f} GB VRAM)"
            if max_vram >= 8.0
            else "CPU / integrated GPU (no dedicated CUDA GPU assumed)"
        )
        return (
            "high_performance",
            "qwen3:8b",
            ["qwen3:4b", "qwen3:14b"] if ram_total_gb >= 30.0 else ["qwen3:4b"],
            f"Detected {ram_total_gb:.1f} GB RAM and {cpu_logical_cores} logical CPU cores ({gpu_note}). "
            "Recommending High-Performance profile with Qwen3 8B; Qwen3 4B is available for fastest interactive responses.",
        )

    if ram_total_gb >= 12.0:
        return (
            "standard",
            "qwen3:4b",
            ["qwen3:1.7b", "qwen3:8b"],
            f"Detected {ram_total_gb:.1f} GB RAM without a high-VRAM dedicated GPU. "
            "Recommending Standard Laptop profile with Qwen3 4B for responsive CPU inference.",
        )

    return (
        "standard",
        "qwen3:1.7b",
        ["qwen3:4b"],
        f"Detected {ram_total_gb:.1f} GB RAM (constrained laptop memory). "
        "Recommending Standard Laptop profile with Qwen3 1.7B (~1.4 GB) to avoid memory pressure.",
    )


def detect_hardware(disk_path: str | None = None) -> HardwareReport:
    """Inspect current machine hardware and compute local model recommendations."""
    mem = psutil.virtual_memory()
    ram_total_gb = round(mem.total / (1024**3), 2)
    ram_available_gb = round(mem.available / (1024**3), 2)
    cpu_physical = psutil.cpu_count(logical=False) or 1
    cpu_logical = psutil.cpu_count(logical=True) or cpu_physical
    disk = psutil.disk_usage(disk_path or os.getcwd())
    disk_free_gb = round(disk.free / (1024**3), 2)

    cpu_model = _detect_cpu_model()
    gpus = _detect_gpus()
    has_dedicated = any(g.is_dedicated for g in gpus)

    if any(g.backend == "cuda" for g in gpus):
        accel = "nvidia_cuda"
    elif any(g.backend == "metal" for g in gpus):
        accel = "apple_metal"
    elif gpus:
        accel = "cpu_with_igpu"
    else:
        accel = "cpu_only"

    rec_profile, rec_model, alt_models, reason = recommend_for_specs(
        ram_total_gb=ram_total_gb,
        cpu_logical_cores=cpu_logical,
        gpus=gpus,
    )

    return HardwareReport(
        os_name=f"{platform.system()} {platform.release()}",
        architecture=platform.machine(),
        cpu_model=cpu_model,
        cpu_physical_cores=cpu_physical,
        cpu_logical_cores=cpu_logical,
        ram_total_gb=ram_total_gb,
        ram_available_gb=ram_available_gb,
        disk_free_gb=disk_free_gb,
        gpus=gpus,
        has_dedicated_gpu=has_dedicated,
        acceleration_mode=accel,
        recommended_profile=rec_profile,
        recommended_model=rec_model,
        alternative_models=alt_models,
        recommendation_reason=reason,
        profiles=CONFIGURATION_PROFILES,
        model_catalog={k: asdict(v) for k, v in MODEL_CATALOG.items()},
    )
