"""Local simulator and model-to-MCP acceptance test."""
import argparse
import asyncio
import json
import os
import sys
import urllib.request
from pathlib import Path
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

MODEL = "qwen3.5:9b"
CONTEXT = 4096
URL = "http://127.0.0.1:11434/api/chat"

def chat(messages, tools=None):
    payload = {"model": MODEL, "messages": messages, "stream": False,
               "options": {"num_ctx": CONTEXT, "temperature": 0}}
    if tools is not None:
        payload["tools"] = tools
    req = urllib.request.Request(URL, data=json.dumps(payload).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=600) as res:
        return json.load(res)["message"]

async def main():
    global MODEL, CONTEXT
    parser = argparse.ArgumentParser()
    parser.add_argument("--protocol-only", action="store_true")
    parser.add_argument("--report", default="mcp-report.json")
    parser.add_argument("--model", default=MODEL)
    parser.add_argument("--context", type=int, choices=[2048, 4096, 8192], default=4096)
    args = parser.parse_args()
    MODEL, CONTEXT = args.model, args.context
    Path(args.report).unlink(missing_ok=True)
    path = Path(sys.executable).parent / "lvbridge"
    report = {"protocol": False, "model_tool_call": False}
    params = StdioServerParameters(command=str(path), args=[
        "serve", "--mode", "mcp-stdio", "--backend", "simulator"])
    async with stdio_client(params) as (r, w):
        async with ClientSession(r, w) as session:
            await session.initialize()
            tools = (await session.list_tools()).tools
            names = {t.name for t in tools}
            required = {"lv_status", "lv_build_graph", "lv_run_and_read", "lv_catalog_search"}
            assert required <= names, names
            report["tools"] = sorted(names)
            async def call(name, values):
                result = await session.call_tool(name, values)
                assert not result.isError, result
                data = json.loads(result.content[0].text)
                assert data.get("ok", True), data
                return data
            status = await call("lv_status", {})
            print("STATUS:", json.dumps(status), flush=True)
            plan = {"vi_path":"calibration_demo.vi", "new_vi":True,
                    "nodes":[
                        {"id":"x","name":"Numeric Control","label":"x","target":"front_panel"},
                        {"id":"gain","name":"Numeric Control","label":"gain","target":"front_panel"},
                        {"id":"offset","name":"Numeric Control","label":"offset","target":"front_panel"},
                        {"id":"mul","name":"Multiply","target":"block_diagram"},
                        {"id":"add","name":"Add","target":"block_diagram"},
                        {"id":"y","name":"Numeric Indicator","label":"y","target":"front_panel"}],
                    "wires":[{"from_id":a,"to_id":b,"to_terminal":c} for a,b,c in [
                        ("x","mul","x"),("gain","mul","y"),("mul","add","x"),
                        ("offset","add","y"),("add","y","value")]],
                    "cleanup":True,"check_errors":True,"save":False}
            await call("lv_build_graph", {"plan":plan})
            data = await call("lv_run_and_read", {"vi_path":plan["vi_path"],
                        "inputs":{"x":12.5,"gain":2,"offset":5},"outputs":["y"]})
            assert data["outputs"]["y"] == 30, data
            report.update(protocol=True, calibration_output=30)
            print("PASS: MCP calibration = 30", flush=True)
            if not args.protocol_only:
                t = next(t for t in tools if t.name == "lv_status")
                schemas = [{"type":"function","function":{"name":t.name,
                    "description":t.description,"parameters":t.inputSchema}}]
                messages = [{"role":"user","content":"Call lv_status now to check the actual LabVIEW backend. Do not answer from memory."}]
                reply = await asyncio.to_thread(chat, messages, schemas)
                calls = reply.get("tool_calls") or []
                assert calls, "Model returned no tool call"
                messages.append(reply)
                for item in calls:
                    fn = item["function"]
                    assert fn["name"] == "lv_status", fn
                    values = fn.get("arguments", {})
                    if isinstance(values, str):
                        values = json.loads(values)
                    result = await call("lv_status", values)
                    messages.append({"role":"tool","tool_name":"lv_status",
                                     "content":json.dumps(result)})
                final = await asyncio.to_thread(chat, messages)
                report.update(model_tool_call=True, model=MODEL,
                              model_reply=final.get("content",""))
                print("PASS: Selected model invoked MCP", flush=True)
    Path(args.report).write_text(json.dumps(report, indent=2))
    print("MCP_TEST_SUCCESS" if args.protocol_only else "AI_MCP_TEST_SUCCESS")

if __name__ == "__main__":
    asyncio.run(main())
