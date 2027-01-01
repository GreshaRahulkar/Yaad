


## Yaad — Your Personal AI Memory Vault
Yaad is an AI-powered digital memory assistant developed to simplify the process of storing and retrieving personal information.

The project combines backend development, REST API integration, database management, AI/LLM integration, document processing and information retrieval to create a practical personal knowledge management system.

By integrating the Google Gemini API with hybrid search techniques, Yaad transforms scattered information into an organised and searchable personal memory vault.

### Remember everything. Just ask Yaad.

Save notes, screenshots, PDFs, voice notes, videos and links in one place — then retrieve useful information through natural-language questions.


<img src = "<img width="1500" height="800" alt="Screenshot 2026-12-31 164834" src="https://github.com/user-attachments/assets/ced23331-b906-4e99-838d-288d81c77695" />">
<img src="<img width="1500" height="800" alt="Screenshot 2026-12-31 164800" src="https://github.com/user-attachments/assets/b6829c24-13b5-445b-bb2f-13a870989c74" />">

![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/Backend-FastAPI-009688?logo=fastapi&logoColor=white)
![Gemini](https://img.shields.io/badge/AI-Google%20Gemini-4285F4?logo=google&logoColor=white)
![Search](https://img.shields.io/badge/Search-BM25%20%2B%20Semantic-orange)
![Status](https://img.shields.io/badge/Project-Implemented-success)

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


## 🗂️ Project Structure
flowchart 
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



