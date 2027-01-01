


## 🧠  Yaad — Your Personal AI Memory Vault
Yaad is an AI-powered digital memory assistant developed to simplify the process of storing and retrieving personal information.

The project combines backend development, REST API integration, database management, AI/LLM integration, document processing and information retrieval to create a practical personal knowledge management system.

By integrating the Google Gemini API with hybrid search techniques, Yaad transforms scattered information into an organised and searchable personal memory vault.

### Remember everything. Just ask Yaad.

Save notes, screenshots, PDFs, voice notes, videos and links in one place — then retrieve useful information through natural-language questions.

![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/Backend-FastAPI-009688?logo=fastapi&logoColor=white)
![Gemini](https://img.shields.io/badge/AI-Google%20Gemini-4285F4?logo=google&logoColor=white)
![Search](https://img.shields.io/badge/Search-BM25%20%2B%20Semantic-orange)
![Status](https://img.shields.io/badge/Project-Implemented-success)




<img width="1500" height="800" alt="Screenshot 2026-12-31 164834" src="https://github.com/user-attachments/assets/ced23331-b906-4e99-838d-288d81c77695" />
<img width="1851" height="892" alt="Screenshot 2026-12-30 220237" src="https://github.com/user-attachments/assets/699c4bbf-6af8-40d2-930c-174d5250d389" />





## 🛠️ Technology Stack

| Job | Tool | Why This One |
|---|---|---|
| Server Language | **Python 3.11+** | Best for AI and data processing |
| Server Framework | **FastAPI + Uvicorn** | Simple, fast, serves both the API and web page, and provides a test page for every endpoint |
| Web Page | **Plain HTML, CSS and JavaScript** | No framework, no build step; easy to understand and maintain |
| Storage | **JSON File** (Python's built-in `json`) | Nothing to install; allows easy access to stored memories |
| Similarity Maths | **NumPy** | Compares embeddings quickly and efficiently |
| AI Model (Answers) | **Google Gemini API** | Generates contextual, AI-powered answers using retrieved memories |
| Embeddings | **Gemini Embedding API** | Converts text into numerical vectors for semantic search |
| Text from Images | **Tesseract OCR (`pytesseract`)** | Free, open-source, supports English and Hindi |
| Text from PDFs | **PyPDF** | Simple Python-based PDF text extraction |
| Voice to Text | **Faster-Whisper** | Free, open-source, runs on CPU and handles Hindi |
| Text from Web Pages | **Trafilatura** | Extracts the main article content from web pages |
| Keyword Search | **rank-bm25** | A lightweight library for keyword-based search and ranking |
| Testing | **pytest** | Python testing framework for validating application functionality |


🔐 Privacy and Security Notes
- Keep .env, API keys, local database files, uploaded personal files and private evaluation data out of version control.
- Use the application's account isolation and authentication features; do not share accounts for private memories.
- Since Yaad uses the Gemini API, content sent for Gemini processing is transmitted to Google's service.

### 🧭How It Works
<img width="1536" height="1024" alt="Yaad Memory and Question Flowchart" src="https://github.com/user-attachments/assets/dc33bfae-bd88-489a-8dc2-006604a7e489" />


Step 1 — Memory Collection

Users save information through the web interface by entering text, pasting links or uploading files.

Step 2 — Content Processing

The FastAPI backend processes different content types using appropriate extraction techniques such as OCR, PDF text extraction and speech-to-text.

Step 3 — AI Processing

The extracted content is processed using the Google Gemini API to support AI-powered indexing and information understanding.

Step 4 — Memory Storage

Processed memories, metadata and associated files are stored in the application's database and file storage.

Step 5 — Hybrid Retrieval

When a user asks a question, Yaad searches the saved memories using BM25 keyword matching and semantic retrieval.

Step 6 — AI Response Generation

Relevant memories are provided as context to the Gemini API, which generates a contextual response based on the retrieved information.

Step 7 — Source Display

The final response is displayed in the chat interface along with relevant saved memory references.


## ⚙️ Installation & Setup

### 1. Clone the Repository

```bash
git clone <your-repository-url>
cd yaad
```

### 2. Create and Activate a Virtual Environment

**Windows (PowerShell):**

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

**macOS / Linux:**

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure Environment Variables

Create a `.env` file in the root directory of the project.

```env
GEMINI_API_KEY=your_gemini_api_key
```

Get your Gemini API key from [Google AI Studio](https://aistudio.google.com/apikey).

### 5. Run the Application

Start the FastAPI server:

```bash
uvicorn main:app --reload
```

### 6. Open the Application

Open your browser and visit:

```text
http://127.0.0.1:8000
```

The Yaad application should now be running locally!



