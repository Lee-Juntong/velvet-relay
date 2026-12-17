"""Optional runtime entry points. JSON-RPC approvals default to denial."""
import asyncio
import json
import os
import shutil
import subprocess
import sys
import urllib.request
import uuid


def rpc_agent(command, prompt, model, *, acp=False):
    command = [shutil.which(command[0]) or command[0], *command[1:]]
    with subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding="utf-8") as proc:
        def send(**fields):
            if acp:
                fields["jsonrpc"] = "2.0"
            print(json.dumps(fields), file=proc.stdin, flush=True)

        chunks = []

        def request(number, method, **params):
            send(id=number, method=method, params=params)
            for raw in proc.stdout:
                event = json.loads(raw)
                name = event.get("method")
                data = event.get("params", {})
                if name and "id" in event:
                    if name == "session/request_permission":
                        send(id=event["id"], result={"outcome":{"outcome":"cancelled"}})
                    elif name.endswith("requestApproval"):
                        send(id=event["id"], result={"decision":"decline"})
                    else:
                        send(id=event["id"], error={"code":-32601, "message":"Unsupported request"})
                elif name == "session/update":
                    update = data["update"]
                    if update["sessionUpdate"] == "agent_message_chunk" and update["content"]["type"] == "text":
                        chunks.append(update["content"]["text"])
                elif name == "item/completed" and data["item"]["type"] == "agentMessage":
                    chunks.append(data["item"]["text"])
                elif name == "turn/completed":
                    if data["turn"]["status"] != "completed":
                        raise RuntimeError("Codex turn failed")
                    return
                elif event.get("id") == number:
                    if "error" in event:
                        raise RuntimeError(event["error"].get("message"))
                    if method != "turn/start":
                        return event["result"]
            raise RuntimeError("Agent disconnected")

        try:
            info = dict(name="velvet_relay", title="Velvet Relay", version="0.2.0")
            if acp:
                request(1, "initialize", protocolVersion=1, clientInfo=info, clientCapabilities={})
                session = request(2, "session/new", cwd=os.getcwd(), mcpServers=[])["sessionId"]
                if model:
                    request(3, "session/set_model", sessionId=session, modelId=model)
                result = request(4, "session/prompt", sessionId=session, prompt=[dict(type="text", text=prompt)])
                if result.get("stopReason") != "end_turn":
                    raise RuntimeError("Incomplete ACP turn")
                return "".join(chunks)
            request(1, "initialize", clientInfo=info)
            send(method="initialized")
            thread = request(2, "thread/start", cwd=os.getcwd(), ephemeral=True, sandbox="read-only",
                             approvalPolicy="never", **({"model": model} if model else {}))
            request(3, "turn/start", threadId=thread["thread"]["id"], input=[dict(type="text", text=prompt)])
            return "\n".join(chunks)
        finally:
            proc.stdin.close()
            try:
                proc.wait(3)
            except subprocess.TimeoutExpired:
                proc.terminate()


async def claude(prompt, model):
    from claude_agent_sdk import ClaudeAgentOptions, ResultMessage, query
    options = ClaudeAgentOptions(model=model or None, permission_mode="dontAsk", tools=[])
    async for event in query(prompt=prompt, options=options):
        if isinstance(event, ResultMessage) and not event.is_error and event.result:
            return event.result
    raise RuntimeError("Claude SDK returned no answer")


def autobyteus(adapter, prompt, model):
    from websockets.sync.client import connect
    base = adapter["server"].rstrip("/")
    headers = {}
    if "key_env" in adapter:
        headers["Authorization"] = "Bearer " + os.environ[adapter["key_env"]]

    def graphql(query, **variables):
        data = json.dumps(dict(query=query, variables=variables)).encode()
        req = urllib.request.Request(base + "/graphql", data, {**headers, "Content-Type":"application/json"})
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.load(r)["data"]

    create = "mutation($i:CreateAgentRunInput!){createAgentRun(input:$i){success runId}}"
    result = graphql(create, i=dict(agentDefinitionId=adapter["definition"], workspaceRootPath=adapter["workspace"],
                                     llmModelIdentifier=model, autoExecuteTools=False))["createAgentRun"]
    if not result["success"]:
        raise RuntimeError("AutoByteus rejected run")
    run_id = result["runId"]
    try:
        address = base.replace("http", "ws", 1) + "/ws/agent/" + run_id
        with connect(address, additional_headers=headers) as ws:
            mid = "velvet-" + uuid.uuid4().hex
            ws.send(json.dumps(dict(type="SEND_MESSAGE", payload=dict(content=prompt, message_id=mid,
                dedupe_key="agent_run_input:velvet:" + mid, context_file_paths=[], image_urls=[]))))
            chunks, completed = [], []
            for raw in ws:
                event = json.loads(raw)
                kind, data = event["type"], event.get("payload", {})
                if kind == "SEGMENT_CONTENT" and data.get("segment_type") == "text":
                    chunks.append(data["delta"])
                if kind == "SEGMENT_END":
                    item = data.get("item") or {}
                    if data.get("segment_type") == "text" or item.get("type") == "agentMessage":
                        completed.append(data.get("text") or item.get("text") or "")
                if kind == "AGENT_STATUS" and data.get("status") == "idle" and (chunks or any(completed)):
                    return "".join(chunks) or "\n".join(completed)
                if kind in ("ERROR", "TOOL_APPROVAL_REQUEST"):
                    break
            raise RuntimeError("No AutoByteus answer")
    finally:
        graphql("mutation($id:String!){terminateAgentRun(agentRunId:$id){success}}", id=run_id)


def invoke(kind, adapter, prompt, model):
    if kind == "claude-sdk":
        return asyncio.run(claude(prompt, model))
    if kind == "autobyteus":
        return autobyteus(adapter, prompt, model)
    if kind == "codex-app":
        return rpc_agent(adapter.get("command", ["codex", "app-server"]), prompt, model)
    if kind == "grok" or kind == "acp":
        command = adapter.get("command", ["grok", "agent", "stdio"])
        if kind == "grok" and model and command[-1] == "stdio":
            command = [*command[:-1], "--model", model, "stdio"]
            model = None
        return rpc_agent(command, prompt, model, acp=True)
    raise ValueError("Unknown bridge")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    print(invoke(**json.load(sys.stdin.buffer)))
