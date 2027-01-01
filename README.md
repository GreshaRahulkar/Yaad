


## Yaad — Your Personal AI Memory Vault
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
<img width="1500" height="800" alt="Screenshot 2026-12-31 164800" src="https://github.com/user-attachments/assets/b6829c24-13b5-445b-bb2f-13a870989c74" />





### How It Works
<img width="1536" height="1024" alt="Yaad Memory and Question Flowchart" src="https://github.com/user-attachments/assets/dc33bfae-bd88-489a-8dc2-006604a7e489" />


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



