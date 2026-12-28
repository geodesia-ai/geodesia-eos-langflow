# What was tested

26 December 2026, with a real EOS service (1.11.1). Screenshots are in `screenshots/`.

| Langflow | Why this version | Components against EOS | Ready flow on the real server | Components in the menu |
|---|---|---|---|---|
| 1.14.1 | latest open source release | passed | passed | yes, six components, dragged into a flow |
| 1.11.2 | shipped with the watsonx Orchestrate kit 3.0.0 | passed | passed | yes, six components, dragged into a flow |
| 1.7.1 | shipped with kit 2.12.4 | passed | passed | yes, six components listed by the server; editor not opened |
| 1.5.0.post2 | shipped with kit 1.15.0, oldest version IBM accepts | passed | passed | **no**, cause not found |

"Components against EOS" covers: true and false answers, one rewrite with a test model, one rewrite with a real language model where the image has the package for it, Think deeper, EOS off, wrong key, EOS unreachable, context, prompt, memory, receipt. The online check was run on 1.11.2 only.

Langflow 1.14.1 shows "1 component needs updates" on the ready flow: it is Langflow's own *Chat Output*, saved with the older version. The flow runs all the same.

The Langflow versions come from the settings file inside each IBM kit.

For watsonx Orchestrate:

- The import check of IBM's kit 3.0.0 (`ibm-watsonx-orchestrate-core`) accepts the flow, with no extra package.
- The flow runs on the bare engine lfx 1.11.2, without the Langflow server, with the variables named as the connection `geodesia` provides them.

## Not tested

- The import and a run inside a live watsonx Orchestrate account: it needs an IBM account.
- Langflow Desktop.
- IBM Elite Support for Langflow: IBM describes it as support for the open source code, no separate copy was tried.

## Run the tests again

You need Docker, a running EOS and its key in `EOS_KEY`. `EOS_NETWORK` and `EOS_URL_IN_NETWORK` say on which Docker network EOS is, and its address there.

    python3 build.py && tests/flow.sh            build the components and the ready flow
    tests/run.sh 1.11.2 online                   components, one version
    tests/all_servers.sh                         real servers and ready flow (SCREENS=1: pictures of the editor)
    tests/ibm_import.py flows/geodesia_eos_answer_check.json
    tests/lfx_only.py LFX_COMMAND EOS_URL        bare engine

## 27 December 2026: new fields of EOS
Parts of the question without an answer, suggestion, exception, required check that did not run, sentence not sent online, old text kept until the last piece of a document is in: all tested without network, with the shared cases. The shared Python client was also run on a real EOS that has these fields. Later the same day, with a test build of EOS 1.14 that sends them: inside the real Langflow 1.5.0, 1.11.2 and 1.14.1: all passed.

## 28 December 2026: the original file
The file goes with the passages (PDF, HTML, Markdown); an older EOS, a file too large, of another kind or that cannot be downloaded leaves the text alone and never stops the loading: tested without network.

Later the same day, inside the real Langflow 1.5.0 and 1.14.1, with a test build of EOS 1.14: two pages of a public medicine leaflet with tables, PDF given to *Documents*; EOS read the tables from the file. Six answers with Think deeper: three true accepted, three with the number of another cell stopped, in both versions. This was one document that had been used before in the tests: it shows that the path works, not how often EOS is right. Found and corrected on the way: a file address that Langflow refuses stopped the loading; now the text goes alone and the result says why.

## 28 December 2026: two versions of a document, an exception left out

A sentence that is true only in the older version of a document is shown as not confirmed, with the reason. An answer that leaves out an exception of the source is shown with a warning and with what it leaves out. Tested without network, with the shared cases.
