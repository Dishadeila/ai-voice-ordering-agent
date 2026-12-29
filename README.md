# AI Voice Ordering Agent — Retailer Distributors

Conversational voice agent that lets retailer distributors place orders by
speaking: product search over a large SKU catalog, quantity capture,
confirmation flow and order creation. In my professional work at
Tech Mahindra this system serves **1,000+ distributors** ordering from a
**5,000+ SKU** catalog.

> Portfolio implementation demonstrating the architecture of my professional
> project; the original production code and data are employer-confidential, so
> this repository is a clean-room rebuild with a generated sample catalog.

## Architecture

```mermaid
flowchart LR
    C[Distributor call] --> STT[Amazon Transcribe<br/>speech-to-text]
    STT --> NLU[Intent + entity parsing<br/>Amazon Lex / dialogue core]
    NLU --> DM[Dialogue state machine<br/>quantity → confirm → order]
    DM --> CAT[(Catalog search<br/>5,000+ SKUs)]
    DM --> ORD[Order creation]
    DM --> TTS[Amazon Polly<br/>text-to-speech]
    TTS --> C
```

## Features

- Catalog search over a generated 5,000-SKU distributor catalog, with
  prefix matching that tolerates noisy voice transcripts
- Intent/entity parsing for orders: product phrase + quantity as digits or
  number words ("order twenty cases of cola…")
- Dialogue state machine: add item → quantity prompt when missing →
  cart summary → explicit confirmation before the order is placed
- Stock validation, cart totals, cancellation flow, order IDs
- Optional AWS adapters with clear interfaces: Amazon Transcribe (STT),
  Amazon Polly (TTS), Amazon Lex intent routing
- FastAPI service for session-based dialogue (`/dialogue`, `/catalog/search`)

## Tech Stack

Python · FastAPI · Amazon Lex · Amazon Transcribe · Amazon Polly ·
AWS Lambda / DynamoDB (session state in production) · conversational AI design

## Setup

```bash
git clone https://github.com/dishadeila/ai-voice-ordering-agent.git
cd ai-voice-ordering-agent
# Core demo/tests need no installs. For API + AWS adapters:
pip install -r requirements.txt
```

## Run the demo (offline, simulated transcripts)

```bash
python demo.py
```

Sample conversation:

```
Distributor: Order 20 cases of cola classic 500ml please
Agent:       Added 20 x Cola Classic 500ml (...). Add another item or say 'place order'.
Distributor: I need potato chips classic 200g
Agent:       How many units of Potato Chips Classic 200g ... would you like?
Distributor: ten
Agent:       Added 10 x Potato Chips Classic 200g ...
Distributor: place order
Agent:       Please confirm your order: ... Say yes to confirm or no to cancel.
Distributor: yes
Agent:       Order ORD-XXXXXXXX confirmed ...
```

## Run the API

```bash
uvicorn voice_agent.api:app --reload
curl -X POST localhost:8000/dialogue -H 'Content-Type: application/json' \
  -d '{"session_id": "call-1", "utterance": "order 20 cola classic 500ml"}'
```

| Endpoint | Method | Description |
|---|---|---|
| `/health` | GET | Service status + catalog size |
| `/catalog/search?q=` | GET | Search SKUs by product phrase |
| `/dialogue` | POST | `{session_id, distributor_id, utterance}` → agent reply |

## Tests

```bash
python -m unittest discover -s tests -v
```

## Project Structure

```
ai-voice-ordering-agent/
├── voice_agent/
│   ├── core.py       # catalog, parsing, dialogue state machine, orders
│   ├── adapters.py   # optional Lex / Transcribe / Polly adapters
│   └── api.py        # FastAPI service
├── demo.py           # offline simulated-call demo
└── tests/test_voice_agent.py
```

## Skills Demonstrated

Voice AI & conversational design · dialogue state management ·
intent/entity extraction · catalog search at 5,000+ SKU scale · Python ·
FastAPI · Amazon Lex / Transcribe / Polly on AWS

## License

MIT — see [LICENSE](LICENSE).
