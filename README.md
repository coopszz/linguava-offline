# LINGUAVA — Offline Multilingual Voice Assistant

An offline-first local AI voice assistant built with **Python**, **Streamlit**, **Ollama (`gemma3:1b`)**, and **OpenAI Whisper**.  
Features dual interfaces (**Modern Mode** with voice wave animations and **Simple Mode** for slower, clearer speech), local chat history (`chat_history.json`), and pre-cached audio fallbacks.

---

## 1. Prerequisites (Install First)

Before running the project, install these apps:

- **Python 3.10 or newer** (on Windows, make sure to check *"Add Python to PATH"*)
- **Ollama** — [ollama.com/download](https://ollama.com/download)
- **FFmpeg** — required by Whisper for audio processing
- **Git** — [git-scm.com](https://git-scm.com)
  
| App / Tool | Why LINGUAVA Needs It | Ubuntu | Windows |
| :--- | :--- | :--- | :--- |
| **Python 3.10+** | Runs Streamlit, Whisper, and Ollama scripts | Usually pre-installed (`python3-venv`) | Download from [python.org](https://www.python.org/downloads/) *(check "Add python.exe to PATH")* |
| **Ollama** | Runs the local offline AI (`gemma3:1b`) | `curl -fsSL https://ollama.com/install.sh \| sh` | `irm https://ollama.com/install.ps1 \| iex` (PowerShell) or download from [ollama.com](https://ollama.com/download) |
| **FFmpeg** | Required by OpenAI Whisper to process microphone audio | `sudo apt install ffmpeg` | `choco install ffmpeg` or `scoop install ffmpeg` (or download from [gyan.dev](https://www.gyan.dev/ffmpeg/builds/) and add to PATH) |
| **Git** | Clones the repository from GitHub | `sudo apt install git` | Download from [git-scm.com](https://git-scm.com/download/win) |

---

---

## 2. Setup & Launch on Ubuntu / Linux

```bash
# 1. Install system dependencies
sudo apt update && sudo apt install -y git curl ffmpeg python3-venv

# 2. Install Ollama & pull the local model
curl -fsSL [https://ollama.com/install.sh](https://ollama.com/install.sh) | sh
ollama pull gemma3:1b

# 3. Clone the repository
git clone [https://github.com/coopszz/linguava-offline.git](https://github.com/coopszz/linguava-offline.git)
cd linguava-offline

# 4. Create & activate virtual environment
python3 -m venv .venv
source .venv/bin/activate

# 5. Install Python dependencies
pip install --upgrade pip
pip install -r requirements.txt

# 6. Launch LINGUAVA
streamlit run app.py
```

---

## 3. Setup & Launch on Windows (PowerShell)

Open **PowerShell** and run:

```powershell
# 1. Install Ollama (if not already installed via ollama.com)
irm [https://ollama.com/install.ps1](https://ollama.com/install.ps1) | iex
ollama pull gemma3:1b

# 2. Install FFmpeg (using Chocolatey or Scoop)
# Chocolatey: choco install ffmpeg -y
# Scoop:      scoop install ffmpeg

# 3. Clone the repository
git clone [https://github.com/coopszz/linguava-offline.git](https://github.com/coopszz/linguava-offline.git)
cd linguava-offline

# 4. Create & activate virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# If PowerShell blocks script activation, run this once and re-run Activate.ps1:
# Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser

# 5. Install Python dependencies
pip install --upgrade pip
pip install -r requirements.txt

# 6. Launch LINGUAVA
streamlit run app.py
```

---

## 4. Access the App

Once running, open your browser to:
**`http://localhost:8501`**

*(Ensure Ollama is running in the background before sending a prompt.)*
