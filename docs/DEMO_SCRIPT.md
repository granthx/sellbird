# Screen-Recorded Demo Walkthrough (5–10 Minutes)

Follow this checklist to record a crisp 5–10 minute demonstration covering **every single item in Assignment Section 11 (Steps 9–20)** plus Section 6 (Failure Handling) and Section 8 (Offline Acceptance Test).

---

## Pre-Recording Setup (1 minute before recording)
1. Ensure Ollama is running (`ollama list` shows `qwen3:4b` and `qwen3:1.7b`).
2. Start the app from `harvey-local/`:
   ```powershell
   .\.venv\Scripts\python.exe run_local_agent.py
   ```
3. Open `http://127.0.0.1:8000` in your browser.

---

## Live Recording Flow

### Part A — Hardware Awareness, Multi-Product Setup & Local AI (Minutes 0:00–4:30)
1. **System & Hardware Overview (Tab 7 — System & Audit Logs):**
   - Point out detected CPU, RAM, GPU (no dedicated NVIDIA GPU required), **Standard vs High-Performance** profiles, active local model (`qwen3:4b` at `http://127.0.0.1:11434`), and `$0.00` cost indicator.
2. **Step 9 & 10 — Business Profile Generation (Tab 1 — Business Profile):**
   - Show the locally stored company documents for **NovaStack Systems** (you can also add a quick local note).
   - Click **Generate Business Profile (Local AI)** and show the structured output generated locally by Qwen3.
3. **Step 11 — Multi-Product & Product-Specific ICP Generation (Tab 2 — Products & ICP):**
   - Show the two distinct products: **FlowPilot CI** (DevOps/CI-CD) and **ShieldGrid Compliance** (SOC 2/HIPAA).
   - Click **Generate Product ICP** on both products — highlight how industries, buyer titles, pain points, and buying triggers are completely tailored per product, and show the local Sentence-Transformers embedding badge.
4. **Step 12–16 — Prospect Research, Signals, Problem Statement & Scoring (Tab 3 & Tab 4):**
   - With **FlowPilot CI** active in the top Product Switcher, select **Meridian Pay**.
   - Show the locally stored prospect documents (and mention the isolated **Optional Public-Web Collector** using BS4/Playwright/Scrapy).
   - Click **Run Full Offline Pipeline** (or trigger steps individually: *3. Research → 4. Classify Signals → 5. Problem Statement → 7. Hybrid Score → 6. Generate Email*).
   - Open **Tab 4 (Scored Pipeline)**, click **Run Deterministic + Embedding Score All**, and show how **Meridian Pay** ranks high for *FlowPilot CI* while **Oakridge Bakery** ranks lowest.
   - **Switch Active Product** in the top bar to **ShieldGrid Compliance** and click **Run Deterministic + Embedding Score All** to prove true **multi-product behavior** (now **CarePulse Diagnostics** / **VaultLine Treasury** jump to the top!).
5. **Step 17 — Personalised Sales Emails (Tab 5 — Outreach Studio):**
   - Show the generated cold email for Meridian Pay with its **Grounded Local Evidence Citations** and explicitly point out the *"Simulated Sending Mode"* label.
6. **Step 18 — Reply Classification (Tab 6 — Reply Triage):**
   - Click **Classify Reply** on 2 sample conversations (e.g., *Meridian Pay — interested* and *CarePulse — objection*). Show intent, confidence, recommended pipeline stage, and suggested reply.
7. **Step 19 — Local Model Inference Logs (Tab 7 — System & Audit Logs):**
   - Scroll to **Local Model Inference Audit Log** — highlight `endpoint: http://127.0.0.1:11434/api/chat`, token counts, latencies, `External LLM Calls: 0`, and `Total Cost: $0.00`.

### Part B — Failure Handling When Ollama Is Unavailable (Minutes 4:30–6:00)
8. **Stop Ollama** (quit Ollama tray icon or run `Stop-Process -Name ollama`).
9. Refresh status in the UI → point out the **prominent red Ollama Unavailable banner** (*"Cloud fallback is permanently disabled"*).
10. Trigger **Classify Reply** or **Run Full Offline Pipeline** while Ollama is stopped:
    - Show that deterministic fallback works immediately AND the LLM job is safely queued in **Tab 7 (Deferred AI Queue)** instead of calling any cloud API.
11. **Restart Ollama** (`ollama serve`), click **Process Queue Now**, and watch the queued job execute locally and transition to `COMPLETED`!

### Part C — Step 20: Final Offline Acceptance Test (Minutes 6:00–8:30)
12. **Turn OFF Wi-Fi / Enable Airplane Mode** visibly on screen!
13. In the UI (still offline!), run a workflow (e.g., generate an ICP or classify a reply) to show it succeeds with zero internet.
14. In a terminal (still with Wi-Fi OFF!), run the automated offline acceptance verifier:
    ```powershell
    .\.venv\Scripts\python.exe scripts\verify_zero_cost.py
    .\.venv\Scripts\python.exe scripts\offline_acceptance_test.py --model qwen3:4b
    ```
15. Show all **8/8 workflows passing** with `External LLM Calls: 0` and `Total Cost: $0.00` while disconnected from the internet!
