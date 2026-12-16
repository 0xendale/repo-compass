from shop.storage import load

def public_order(order_id):
    row = load(order_id)
    return {"status": row["status"]}
