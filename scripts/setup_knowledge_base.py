#!/usr/bin/env python3
"""Set up Onyx knowledge base — document sets, connectors, and agents."""

import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from backend.api.services.onyx_client import OnyxClient


async def main():
    print("=" * 50)
    print(" NSW Permit AI — Knowledge Base Setup")
    print("=" * 50)

    client = OnyxClient()
    results = {"document_sets": [], "connectors": [], "agents": [], "test_query": None}

    # 1. Health check
    print("\n1. Checking Onyx health...")
    healthy = await client.health_check()
    if not healthy:
        print("   FAIL: Onyx is not responding. Is it running?")
        print("   Run: docker-compose up -d")
        sys.exit(1)
    print("   PASS: Onyx is healthy")

    # 2. Create document sets
    print("\n2. Creating document sets...")
    doc_sets = [
        ("nsw_planning_law", "NSW state legislation and SEPPs"),
        ("council_dcps", "Council DCP and LEP documents"),
        ("document_templates", "Document templates and examples"),
    ]
    for name, description in doc_sets:
        try:
            await client.create_document_set(name, description)
            print(f"   PASS: {name}")
            results["document_sets"].append({"name": name, "status": "created"})
        except Exception as e:
            print(f"   WARN: {name} — {e}")
            results["document_sets"].append({"name": name, "status": str(e)})

    # 3. Create connectors from config files
    print("\n3. Creating web connectors...")
    connectors_dir = Path(__file__).parent.parent / "onyx" / "connectors"
    for config_file in sorted(connectors_dir.rglob("*.json")):
        try:
            config = json.loads(config_file.read_text())
            await client.create_connector(config)
            print(f"   PASS: {config['name']}")
            results["connectors"].append({"name": config["name"], "status": "created"})
        except Exception as e:
            print(f"   WARN: {config_file.name} — {e}")
            results["connectors"].append({"name": config_file.name, "status": str(e)})

    # 4. Create agents
    print("\n4. Creating Onyx agents...")
    agents_dir = Path(__file__).parent.parent / "onyx" / "agents"
    for config_file in sorted(agents_dir.glob("*.json")):
        try:
            config = json.loads(config_file.read_text())
            await client.create_agent(config)
            print(f"   PASS: {config['name']}")
            results["agents"].append({"name": config["name"], "status": "created"})
        except Exception as e:
            print(f"   WARN: {config_file.name} — {e}")
            results["agents"].append({"name": config_file.name, "status": str(e)})

    # 5. Test query
    print("\n5. Running test query...")
    test_question = (
        "What are the setback requirements for dual occupancy in R2 zone in Parramatta?"
    )
    try:
        answer = await client.query(test_question)
        print(f"   Q: {test_question}")
        print(f"   A: {answer[:300]}...")
        results["test_query"] = "success"
    except Exception as e:
        print(f"   WARN: Test query failed — {e}")
        print("   This is expected if connectors haven't finished indexing yet.")
        results["test_query"] = str(e)

    # 6. Summary
    print("\n" + "=" * 50)
    print(" Setup Summary")
    print("=" * 50)
    ds_ok = sum(1 for d in results["document_sets"] if d["status"] == "created")
    cn_ok = sum(1 for c in results["connectors"] if c["status"] == "created")
    ag_ok = sum(1 for a in results["agents"] if a["status"] == "created")
    print(f"  Document sets:  {ds_ok}/{len(results['document_sets'])}")
    print(f"  Connectors:     {cn_ok}/{len(results['connectors'])}")
    print(f"  Agents:         {ag_ok}/{len(results['agents'])}")
    print(f"  Test query:     {results['test_query']}")
    print()
    print("Note: Connectors will take time to crawl and index content.")
    print("Check Onyx dashboard at http://localhost:3000 for indexing progress.")


if __name__ == "__main__":
    asyncio.run(main())
