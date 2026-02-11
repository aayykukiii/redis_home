from fastapi import FastAPI, Depends
from sqlalchemy.orm import Session
from sqlalchemy import func
import json
from database.models import Base, Product, Order
from database import engine
from app.crud import redis_client
from database.db import get_db


Base.metadata.create_all(bind=engine)

app = FastAPI()


@app.get("/users/{user_id}/orders")
def get_user_orders(user_id: int, db: Session = Depends(get_db)):
    key = f"user:{user_id}:orders"

    cached = redis_client.lrange(key, 0, -1)
    if cached:
        return [json.loads(o) for o in cached]

    orders = db.query(Order).filter(Order.user_id == user_id).all()

    for order in orders:
        redis_client.rpush(
            key,
            json.dumps({
                "order_id": order.id,
                "product_id": order.product_id
            })
        )

    redis_client.expire(key, 600)
    return orders


@app.get("/products/{product_id}")
def get_product(product_id: int, db: Session = Depends(get_db)):
    key = f"product:{product_id}"

    cached = redis_client.hgetall(key)
    if cached:
        return {
            "name": cached["name"],
            "price": float(cached["price"])
        }

    product = db.query(Product).filter(Product.id == product_id).first()
    if not product:
        return {"detail": "Not found"}

    redis_client.hset(key, mapping={
        "name": product.name,
        "price": product.price
    })
    redis_client.expire(key, 300)

    return product


@app.post("/cache/popular-products")
def cache_popular_products(db: Session = Depends(get_db)):
    key = "popular:products"

    redis_client.delete(key)

    result = (
        db.query(Order.product_id, func.count(Order.id))
        .group_by(Order.product_id)
        .all()
    )

    for product_id, count in result:
        redis_client.zadd(key, {product_id: count})

    redis_client.expire(key, 900)
    return {"status": "ok"}


@app.get("/popular_products")
def get_popular_products():
    key = "popular:products"

    products = redis_client.zrevrange(key, 0, 9, withscores=True)
    return [
        {"product_id": int(pid), "orders": score}
        for pid, score in products
    ]
