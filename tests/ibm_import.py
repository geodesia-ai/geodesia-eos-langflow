"""The import check of IBM's own kit (ibm-watsonx-orchestrate-core): what `orchestrate tools import -k langflow` does before it sends the flow. Usage: ibm_import.py FLOW"""
import json,sys
from ibm_watsonx_orchestrate_core.types.tools.langflow_tool import create_langflow_tool
f=json.load(open(sys.argv[1])); t=create_langflow_tool(f,connections={"geodesia":"00000000-0000-0000-0000-000000000000"},show_details=False); s=t.__tool_spec__
print("name:",s.name); print("input:",s.input_schema.properties); print("output:",s.output_schema.description); print("extra packages:",list(t.requirements)); print("langflow:",s.binding.langflow.langflow_version)
