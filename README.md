<p align="center">
  <a href="https://www.geodesia.ai"><img src="https://raw.githubusercontent.com/geodesia-ai/geodesia-eos-langflow/main/assets/banner.png" alt="Geodesia EOS for Langflow and watsonx Orchestrate: every sentence of an AI answer, checked against your documents" width="100%"></a>
</p>

<p align="center">
  <a href="https://www.geodesia.ai"><img src="https://img.shields.io/badge/website-www.geodesia.ai-0b1b3a?style=for-the-badge" alt="www.geodesia.ai"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/plugin_licence-Apache_2.0-e8b756?style=for-the-badge" alt="Apache 2.0"></a>
</p>

## What is Geodesia EOS?

**EOS, the Epistemic Operating System**, is self-hosted software that stands between your AI assistant and its user. An assistant can sound sure and be wrong: a value taken from a similar product, a rule from the wrong article, a fact that is not in your documents at all. EOS checks the answer before anyone relies on it.

| Step | What EOS does |
|---|---|
| Before the answer | Says whether the passages found are enough, and what to search for |
| After the answer | Judges every sentence: **supported**, **contradicted** or **not in your documents**, with the source |
| When something is wrong | Has the answer rewritten, then checks it again |
| For the record | Can keep a signed receipt of each check |

It works with any language model and runs on your own server, so your documents stay with you. This repository is the **Langflow and watsonx Orchestrate** integration. It needs a running EOS service.

**Learn more at [www.geodesia.ai](https://www.geodesia.ai).**

---

# Geodesia EOS for Langflow and IBM watsonx Orchestrate

Every sentence of an AI answer is checked against your documents by Geodesia EOS. When a sentence does not hold, it is stopped or rewritten.
Six components for Langflow. No change to Langflow, no extra Python package. All judgements come from your EOS service.

## How it looks

A flow that ends with *EOS Verify the answer*.

![A flow that ends with EOS Verify the answer.](screenshots/editor.png)

The same flow in the Playground. The answer said that the warranty lasts 60 months, the manual says 24: that sentence is stopped, the other one goes through.

![The same flow in the Playground. The answer said that the warranty lasts 60 months, the manual says 24: that sentence is stopped, the other one goes through.](screenshots/playground.png)

## Install in Langflow (open source, self-hosted)

You need a running EOS service, version 1.14 or later, and its key.

1. In the folder where you start Langflow:

       mkdir -p custom_components && curl -fsSL https://github.com/geodesia-ai/geodesia-eos-langflow/releases/latest/download/geodesia-eos-langflow.tar.gz | tar -xz -C custom_components

2. Start Langflow with that folder:

       docker run -p 7860:7860 -v ./custom_components:/app/custom_components \
         -e LANGFLOW_COMPONENTS_PATH=/app/custom_components langflowai/langflow:1.14.1

3. In *Settings > Global Variables* create `geodesia_EOS_URL` (generic) and `geodesia_EOS_API_KEY` (credential).
4. Open the category *Geodesia Eos* at the bottom of the component menu and drag the components into your flow. In 1.11.2 the search box does not find them: open the category.

On Langflow 1.5.0 the category does not appear. Import the ready flow, or paste the code as described below.

**Langflow Desktop, or a server where you cannot add a folder:** create a *Custom Component* and paste one file of `geodesia_eos` into its code. Each file stands alone. The administrator must allow custom components.

## Install in IBM watsonx Orchestrate

`flows/geodesia_eos_answer_check.json` is a ready tool. The connection name must be `geodesia`:

    orchestrate connections add -a geodesia
    orchestrate connections configure -a geodesia --env draft -t team -k key_value
    orchestrate connections set-credentials -a geodesia --env draft -e EOS_URL=https://eos.example.com -e EOS_API_KEY=...
    orchestrate tools import -k langflow -f flows/geodesia_eos_answer_check.json -a geodesia

Repeat *configure* and *set-credentials* with `--env live` for production. Your watsonx Orchestrate must be able to reach the EOS address.

The tool takes one text, a JSON with everything:

    {"question": "...", "answer": "...", "documents": [{"title": "...", "text": "..."}]}

Tell your agent: *Before you reply, call geodesia_eos_answer_check with the question, your answer and the passages you used. Give the person the text it returns.*
An agent follows an instruction, it is not forced to. When every answer must be checked, build the whole answer in one Langflow flow that ends with **EOS Verify the answer**, and import that flow.

## The components

| Component | What it does |
|---|---|
| **EOS Verify the answer** | Checks each sentence. With a language model connected, rewrites once what does not hold and checks again |
| **EOS Check the context** | Before answering: are the passages enough, what is missing, hidden instructions. Takes out the passages that are repeated or carry hidden instructions, adds passages from the graph. Connect its *Passages* or *Context as Text* to your prompt |
| **EOS Load documents** | Loads whole documents into the EOS knowledge graph |
| **EOS Correct the prompt** | Corrects your prompt from the sentences EOS stopped |
| **EOS Memory and receipts** | Conflicts, proposals, history, reviews to do, signed receipts |
| **EOS status** | Is EOS ready, and what is switched on |

A typical flow: *Chat Input → your retriever → EOS Check the context → Prompt → Language Model → EOS Verify the answer → Chat Output*.
Connect *Passages* of the context check to *Documents* of the answer check, so that EOS reads what the model read.

Settings of **EOS Verify the answer**:

- **EOS – Epistemic Operating System**: on or off. Off = EOS is not called and the answer says that nobody checked it.
- **Think deeper**: reads the accepted sentences again, tied to the question: it finds sentences that are true in the document but about another case. Slower and stricter. It works best when the documents were loaded with **EOS Load documents**.
- **Online check**: a second look on the web, only if your EOS administrator switched it on. Your documents are never sent. It never changes the check on your documents.
- **Evaluation** output: `action`, `deliverable`, `sentences`, `receipt_id`, for *If-Else* and other components.

## True, but for another case

With EOS on, every accepted sentence is read once more together with the question. A sentence that the document does say, but about another product, patient, rule or condition, is shown as not verified, and the report says what it holds for when EOS can tell. This reading needs EOS 1.8 or newer.

## What EOS says beside the outcome

With a recent EOS the report also says:
- **The answer does not cover the whole question:** you asked two things and the answer has only one. It is not delivered as verified, and the part without an answer is named.
- **⚠️ The source adds…:** the sentence is right, but the source has an exception that the answer does not mention.
- **💡 The document gives…:** the value that the document has instead of the wrong one. It is a suggestion to check, not a verification.
- **A check that your rules require could not run:** the answer is not delivered as verified.
- **🔒 Not sent online:** the online check found private data (an e-mail address, a phone number, a key, a term on your list) and kept the sentence inside.

An answer is delivered as verified only when EOS says that it can be. EOS says so from version 1.14: with an older one every answer carries a notice, so update EOS first.

## The clean context

Before the model reads them, EOS takes out of the passages found those that are **repeated** or carry **hidden instructions**, and says which and why in *Result*.

- EOS decides, not the plugin. If EOS does not reply, nothing is taken out and `context_cleaned` is false.
- Passages that are off topic stay. Taking them out did not make the answers better in our test: out of 400 questions 19 answers got better and 24 got worse, read blind by an AI.
- A passage on the same subject but about another case (for example the dose for children when the question is about adults) counts as on topic. The check of the answer looks at that.

## Tables and scans: the original file

In a passage of plain text a table loses its rows and columns. With the original file EOS reads headings, pages and tables cell by cell, and reads scanned pages with text recognition (OCR) on its own machine. EOS does not keep the file.

Choose the file in **Original File** of *EOS Load documents*, one document at a time. The result says what EOS read of it, or why it was not used.

- With a file that EOS cannot use, the text is loaded alone.
- **PDF, HTML and Markdown**, up to 11 MB and 2,000 passages for each document. Word and Excel files are not read: export them to PDF.
- What EOS cannot read with certainty is marked as not readable and never used to confirm a sentence.
- For scanned pages use 200 dpi or more. Below 140 dpi EOS says that the scan is coarse.
- A scanned page takes 3 to 15 seconds, depending on the machine. After 4 minutes the remaining pages are left unread, and EOS says how many.

## Good to know

- **EOS status** also says if there is a newer version of the plugin: it asks the public GitHub page of the releases, with nothing about you in the request.
- If EOS does not answer, the result is `NOT_VERIFIED`, never "verified".
- watsonx Orchestrate stops a tool after 120 seconds; the components stop at 100.
- At most 64 passages for each check.
- The answer appears after the check, not word by word.
- Langflow has no place for extra pages or buttons in its chat: the choices are on the component, the report is in the answer.

## Tested versions

Langflow 1.5.0.post2, 1.7.1, 1.11.2 and 1.14.1.

Licence: **Apache 2.0**, see [LICENSE](LICENSE). It covers this integration only: the Geodesia EOS service it connects to is a commercial product, see [www.geodesia.ai](https://www.geodesia.ai).
