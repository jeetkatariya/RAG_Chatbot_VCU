# VCU Financial Aid Assistant - Simple User Guide

**A Non-Technical Overview for Stakeholders**

## 1. What is this system?

Imagine a highly trained librarian who has memorized every handbook, policy, and guide about VCU Financial Aid, State Research (SCHEV), and Federal Student Aid. 

This system is a **digital assistant** that acts like that librarian. When you ask a question, it doesn't just guess or make things up. Instead, it:
1.  **Reads** through thousands of pages of official documents instantly.
2.  **Finds** the exact paragraphs that answer your question.
3.  **Writes** a clear, summarized answer for you, citing exactly where it found the information.

It is designed to help VCU staff answer student questions faster and more accurately.

---

## 2. How does it work?

The system uses a technology called **RAG** (Retrieval-Augmented Generation). Here is the simple process:

1.  **You Ask**: "What is the deadline for the FAFSA?"
2.  **It Searches (Retrieval)**: The system looks through its "digital library" and finds the official documents that mention FAFSA deadlines.
3.  **It Reads & Writes (Generation)**: It takes those specific documents and sends them to an AI model (like a smart brain). The AI reads them and writes a natural answer: *"The priority deadline is March 1st... [Source: VCU Financial Aid Website]"*.

**Why is this better than ChatGPT?**
ChatGPT answers from its general memory, which might be outdated or wrong. This system answers **only** using the documents we gave it, so it is much more accurate and trustworthy.

---

## 3. How to Start the System

To use the assistant on your local computer, follow these steps:

### Prerequisites
*   Ensure the software is installed on your computer (see the technical `README.md` if setting up for the first time).

### Steps to Run
1.  **Open the Terminal**: Look for an application called `Terminal` on your Mac.
2.  **Start the AI Brain**: Type the following command and press Enter:
    ```bash
    ollama serve
    ```
    *(If it says it's already running, that's fine. You can leave this window open).*

3.  **Start the Chat App**: Open a **new** Terminal window (Command+N) and type exactly this:
    ```bash
    cd Desktop/RAG
    python3 rag_app.py
    ```
    
4.  **Open in Browser**: You will see a link appear, usually `http://127.0.0.1:7860`. Copy and paste that into Chrome or Safari.

You can now start asking questions!

---

## 4. Adjusting for Better Results

You will see two sliders on the screen. These are "knobs" you can turn to change how the AI behaves. Here is how to use them in plain English.

### "Top K" (Amount of Reading)
**What it is:** This tells the AI **how many** separate paragraphs or pages to read before answering you.
*   **Default:** 5
*   **Change it to 3**: If the AI is confused or giving too much unrelated information.
*   **Change it to 8 or 10**: If the answer is too short or if the AI says "I can't find that information," but you know it should be there. It forces the AI to look deeper.

### "Min Similarity" (Strictness)
**What it is:** This tells the AI **how picky** it should be about finding a match.
*   **Default:** 0.20
*   **Change it DOWN (e.g., 0.10)**: "Don't be too picky." Do this if the AI keeps saying "I don't know." It allows it to look at documents that are only loosely related.
*   **Change it UP (e.g., 0.40)**: "Be very strict." Do this if the AI is giving you answers that have nothing to do with your question. It tells the AI to ignore anything that isn't a perfect match.

---

## 5. Summary of Terms

*   **RAG**: The technology used. It means "Search first, then Answer."
*   **Chunks**: The documents are cut up into small pieces called chunks. This helps the AI find the specific paragraph you need rather than reading a whole book every time.
*   **Ollama**: The program running the AI on your computer. It allows the system to work privately without sending data to the internet.
*   **Corpus**: The collection of all documents (VCU site, Federal Aid site, etc.) that the system knows about.

---

## 6. Troubleshooting Tips

*   **"I couldn't find that in the current sources"**: 
    1. Try asking the question differently (use keywords like "SAP" or "FAFSA").
    2. Lower the **Min Similarity** slider to 0.15.
    3. Increase the **Top K** slider to 8.
*   **The system is slow**:
    1. Lower the **Top K** slider to 3 (it has less to read).
    2. Check if other heavy programs are running on your computer.
*   **I want to see where the answer came from**:
    Check the box labeled **"Show retrieved context"**. It will show you the exact text user to generate the answer.
