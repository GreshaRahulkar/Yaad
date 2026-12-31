

<div align="center">

# 🧠 Yaad — Your Personal AI Memory Vault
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

## 📸 Screenshots

### 1. Login / Create Account

<p align="center">
  <img src="assets/screenshots/yaad-login.webp" alt="Yaad Login Page" width="90%">
</p>

### 2. Dashboard — Save Memories and Ask Yaad

<p align="center">
  <img src="assets/screenshots/yaad-dashboard.webp" alt="Yaad Dashboard" width="95%">
</p>

---

## 🚀 Key Features

- **Multi-format Memory Storage:** Save text notes, images, screenshots, PDFs, voice notes, videos and web links.
- **AI-Powered Processing:** Uses Google Gemini API to process saved information and generate contextual responses.
- **Natural Language Interaction:** Ask questions in English, Hindi or Hinglish.
- **OCR Integration:** Extract text from images and screenshots for easier searching.
- **PDF Processing:** Extract and retrieve information from uploaded PDF documents.
- **Voice Note Support:** Process voice notes and make their content searchable.
- **Hybrid Search:** Combines BM25 keyword search and semantic retrieval to improve search relevance.
- **AI Chat Assistant:** Retrieves relevant memories and generates contextual answers using Gemini.
- **Source References:** Displays relevant saved memories alongside AI-generated answers.
- **Automatic Face Grouping:** Groups people across saved photos to make memories easier to organise.
- **Category-Based Filtering:** Browse memories by Photos, Videos, Links, Notes, PDFs and Voice.
- **User Authentication:** Provides account-based access and separate memory storage for users.
- **Dark / Light Mode:** Provides a comfortable and interactive user interface.

---

## 🧭 System Architecture & Workflow

Yaad follows two primary workflows:

1. **Saving Memories:** Users upload or enter information, which is processed and stored in their personal memory vault.
2. **Retrieving Memories:** Users ask questions, relevant memories are retrieved using hybrid search, and Gemini generates contextual answers.

### Flowchart

```mermaid
flowchart TD

    A([User]) --> B[Yaad Web Interface]

    subgraph SAVE["1. Saving Memories"]
        B --> C[Enter Text / Upload Files / Paste Links]
        C --> D[FastAPI Backend]

        D --> E{Content Type}

        E -->|Text| F[Text Processing]
        E -->|Images| G[OCR Extraction]
        E -->|PDFs| H[PDF Text Extraction]
        E -->|Voice Notes| I[Speech-to-Text]
        E -->|Links| J[Extract Web Content]
        E -->|Videos| K[Video Processing]

        F --> L[Content Preparation]
        G --> L
        H --> L
        I --> L
        J --> L
        K --> L

        L --> M[Gemini API - AI Processing]
        M --> N[Generate Metadata / Summaries / Tags]
        N --> O[(SQLite Database and File Storage)]
    end

    subgraph SEARCH["2. Asking Yaad"]
        P[User Asks a Question] --> Q[FastAPI Backend]
        Q --> R[Query Processing]
        R --> S[BM25 Keyword Search]
        R --> T[Semantic Search]

        S --> U[Hybrid Search / Ranking]
        T --> U

        U --> V[Retrieve Relevant Memories]
        V --> W[Build Context]
        W --> X[Google Gemini API]
        X --> Y[Generate Contextual Answer]
        Y --> Z[Answer with Sources]
    end

    B --> P
    O --> V
    Z --> B
```

### How It Works

**Step 1 — Memory Collection**

Users save information through the web interface by entering text, pasting links or uploading files.

**Step 2 — Content Processing**

The FastAPI backend processes different content types using appropriate extraction techniques such as OCR, PDF text extraction and speech-to-text.

**Step 3 — AI Processing**

The extracted content is processed using the Google Gemini API to support AI-powered indexing and information understanding.

**Step 4 — Memory Storage**

Processed memories, metadata and associated files are stored in the application's database and file storage.

**Step 5 — Hybrid Retrieval**

When a user asks a question, Yaad searches the saved memories using BM25 keyword matching and semantic retrieval.

**Step 6 — AI Response Generation**

Relevant memories are provided as context to the Gemini API, which generates a contextual response based on the retrieved information.

**Step 7 — Source Display**

The final response is displayed in the chat interface along with relevant saved memory references.

---

## 🛠️ Technology Stack

| Category | Technologies |
|---|---|
| Programming Language | Python |
| Backend Framework | FastAPI |
| Frontend | HTML, CSS, JavaScript |
| AI Integration | Google Gemini API |
| Search | BM25, Semantic Search |
| Database | SQLite |
| Image Processing | OCR |
| PDF Processing | PDF Text Extraction |
| Voice Processing | Speech-to-Text |
| API Communication | REST APIs |
| Version Control | Git, GitHub |

---

## 🗂️ Project Structure

```text
yaad/
│
├── main.py
├── requirements.txt
├── .env
├── .gitignore
│
├── web/
│   ├── index.html
│   ├── style.css
│   └── app.js
│
├── yaad/
│   ├── store.py
│   ├── extract.py
│   ├── search.py
│   └── answer.py
│
├── data/
│   ├── memory.db
│   └── files/
│
├── tests/
│
├── assets/
│   └── screenshots/
│       ├── yaad-login.webp
│       └── yaad-dashboard.webp
│
└── README.md
```


