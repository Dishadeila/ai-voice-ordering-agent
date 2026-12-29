"""Offline demo with simulated voice transcripts: python demo.py"""
from voice_agent import Catalog, VoiceOrderingAgent, generate_catalog

TRANSCRIPT = [
    "Order 20 cases of cola classic 500ml please",
    "Add fifty toned milk premium 1L",
    "I need potato chips classic 200g",   # no quantity -> agent asks
    "ten",
    "place order",
    "yes",
]


def main() -> None:
    catalog = Catalog(generate_catalog(5000))
    print(f"Catalog loaded: {len(catalog.products)} SKUs\n")
    agent = VoiceOrderingAgent(catalog, distributor_id="DIST-1001")
    for utterance in TRANSCRIPT:
        reply = agent.handle(utterance)
        print(f"Distributor: {utterance}")
        print(f"Agent:       {reply.text}  [state={reply.state.value}]\n")
        if reply.order:
            for line in reply.order.lines:
                print(f"  {line.quantity:>3} x {line.product.name:<38} "
                      f"Rs {line.amount:>9.2f}")
            print(f"  Order {reply.order.order_id} total: "
                  f"Rs {reply.order.total:.2f} ({reply.order.status})")


if __name__ == "__main__":
    main()
