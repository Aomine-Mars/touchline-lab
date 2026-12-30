"""Native regression coverage using the original synthetic database fixture."""
import json
from llm import client as llm_client
from tests.test_web import client  # noqa: F401


def payload(report):
    return {key: report[key] for key in ("formation","snapshot_id","career_id","game_date")}


def result(response):
    assert response.status_code == 200
    return next(json.loads(line[5:])["result"] for line in response.text.splitlines()
                if line.startswith("data:") and '"result"' in line)


def test_touchline_report_and_stale_snapshot(client):  # noqa: F811
    r = client.get("/api/touchline/squad?formation=442d")
    assert r.status_code == 200
    report = r.json()
    assert report["formation"] == "442d" and len(report["players"]) == 1
    assert report["players"][0]["name"] == "Alex Rivers"
    assert report["coverage"]["structural"]["required"] == 22
    assert client.get("/api/touchline/squad?formation=invalid").status_code == 400
    assert client.post("/api/touchline/brief",json=payload(report)|{"snapshot_id":-1}).status_code==409


def test_touchline_brief_grounded_and_remote_blocked(client, monkeypatch):  # noqa: F811
    called=[]
    async def fake(llm, messages, tools=None):
        called.append(messages)
        yield "delta",'["recheck"]'
    monkeypatch.setattr(llm_client,"stream_events",fake)
    report=client.get("/api/touchline/squad").json()
    r=result(client.post("/api/touchline/brief",json=payload(report)))
    assert r["source"]=="local_ai" and called and len(r["actions"])<=3
    client.put("/api/settings",json={"llm_base_url":"https://example.invalid/v1"})
    r=result(client.post("/api/touchline/brief",json=payload(report)))
    assert r["source"]=="rule_based" and len(called)==1
