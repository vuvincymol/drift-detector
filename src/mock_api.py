"""A fake orders API we can deliberately break, to demo and test drift detection.

baseline : healthy payload
drifted  : same API after a (silent) breaking release:
   - amount now in paise            (x100)        -> semantic drift
   - order_id became a string                      -> type change
   - status renamed to order_status                -> field removed + added
   - discount is null far more often               -> statistical drift
   - notes now contain phone numbers               -> PII leak
   - new field "channel"                           -> field added
"""
import random

NAMES = ["Arun", "Divya", "Karthik", "Meena", "Ravi", "Priya", "Suresh", "Lakshmi"]
CITIES = ["Coimbatore", "Chennai", "Madurai", "Salem", "Trichy"]
STATUSES = ["placed", "shipped", "delivered", "cancelled"]
NOTES = ["gift wrap", "deliver after 6pm", "leave at door", "ring the bell", "fragile"]


def make_orders(scenario="baseline", seed=0, n=200):
    rnd = random.Random(seed)
    drifted = scenario == "drifted"
    orders = []
    for i in range(n):
        order_id = 1000 + i
        amount = round(rnd.uniform(100, 400), 2)
        o = {
            "order_id": f"ORD-{order_id}" if drifted else order_id,
            "amount": round(amount * 100, 2) if drifted else amount,
            "currency": "INR",
            "customer": {"name": rnd.choice(NAMES), "city": rnd.choice(CITIES)},
            "discount": None if rnd.random() < (0.40 if drifted else 0.02)
                        else round(rnd.uniform(0, 50), 2),
            "notes": (f"Call me at 9{rnd.randint(100000000, 999999999)}"
                      if drifted and rnd.random() < 0.5 else rnd.choice(NOTES)),
            "created_at": f"2026-12-{(i % 28) + 1:02d}T10:00:00",
        }
        status = rnd.choice(STATUSES)
        o["order_status" if drifted else "status"] = status
        if drifted:
            o["channel"] = rnd.choice(["app", "web"])
        orders.append(o)
    return {"count": n, "orders": orders}
