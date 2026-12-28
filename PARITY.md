# Compared with the Dify plugin

The Dify plugin is the reference: same functions, words, marks and outcomes, as far as Langflow and watsonx Orchestrate allow.

| Dify plugin | Here | What differs, and why |
|---|---|---|
| Check the context | EOS Check the context | Same |
| Clean the context | EOS Check the context | Same component as the check: *Passages* are already clean |
| Verify the answer | EOS Verify the answer | Same |
| One rewrite of what does not hold | yes | Connect a language model to the component; in Dify you draw the branch |
| Correct the prompt | EOS Correct the prompt | Write `[[CONTEXT]]` where the documents go: Langflow reads double braces as a variable |
| Memory and receipts | EOS Memory and receipts | Same five choices |
| EOS status | EOS status | Same |
| Knowledge graph built from the documents | EOS Load documents | You place it in the flow that loads your documents. Dify is read in the background; Langflow has no common store of documents to read |
| Tables and scans read from the original file | **Original File** of EOS Load documents | One document at a time |
| EOS – Epistemic Operating System (on / off) | yes | On the component |
| Think deeper, Online check | yes | On the component |
| Evaluate as of (YYYY-MM-DD) | yes | Same |
| Show the report | yes | Dify returns the report as a separate variable |
| Buttons in the chat | no | The Langflow chat and watsonx Orchestrate do not let a component add buttons. The choice can follow another component of the flow |
| Pages: Answer panel, Knowledge, Chat, Lab, Memory, Dashboard | no | Langflow components cannot serve pages. The report has the same content as the panel's sentence list |
| Case and round | no | The rewrite is inside the component, which numbers the two rounds itself |
| Languages | English | Dify also has Italian |

The components have "EOS" in front of the name, because the Langflow menu mixes the components of every author.
