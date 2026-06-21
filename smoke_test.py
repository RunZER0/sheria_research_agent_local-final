import asyncio
import json

import httpx


async def main():
    url = "http://127.0.0.1:8000/api/chat"
    payload = {
        "message": "What are the Kenyan legal authorities on procedural fairness in employment termination?",
        "session_id": "smoke-session",
        "kenya_legal_mode": True,
        "strict_mode": True,
    }

    async with httpx.AsyncClient(timeout=None) as client:
        async with client.stream("POST", url, json=payload) as resp:
            if resp.status_code != 200:
                print("Server returned", resp.status_code)
                print(await resp.aread())
                return

            async for line in resp.aiter_lines():
                if not line:
                    continue
                if not line.startswith("data: "):
                    continue
                try:
                    ev = json.loads(line[6:])
                except Exception as e:
                    print("failed to parse event:", e, line)
                    continue
                print(json.dumps(ev, ensure_ascii=False))
                if ev.get("type") == "run_finished":
                    break


if __name__ == "__main__":
    asyncio.run(main())
