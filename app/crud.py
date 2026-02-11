import json
from sqlalchemy.orm import Session
from sqlalchemy import func
import redis
from database.models import Order, Product, User


redis_client = redis.Redis(
    host="localhost",
    port=6379,
    decode_responses=True
)


def get_user_orders(user_id: int, db: Session):
    redis_key = f"user:{user_id}:orders"
    cached_orders = redis_client.lrange(redis_key, 0, -1)
    if cached_orders:
        return [json.loads(order) for order in cached_orders]
    orders = db.query(Order).filter(Order.user_id == user_id).all()
    for order in orders:
        redis_client.rpush(
            redis_key,
            json.dumps({
                "order_id": order.id,
                "product_id": order.product_id
            })
        )
    redis_client.expire(redis_key, 600)
    return orders


def get_product_hash(product_id: int, db: Session):
    redis_key = f"product:{product_id}"
    cached_product = redis_client.hgetall(redis_key)
    if cached_product:
        return cached_product
    product = db.query(Product).filter(Product.id == product_id).first()
    if not product:
        return None
    redis_client.hset(redis_key, mapping={
        "name": product.name,
        "price": product.price
    })
    redis_client.expire(redis_key, 300) 
    return {"name": product.name, "price": product.price}


def cache_popular_products(db: Session):
    redis_key = "popular:products"
    result = (
        db.query(Order.product_id, func.count(Order.id))
        .group_by(Order.product_id)
        .all()
    )

    for product_id, score in result:
        redis_client.zadd(redis_key, {product_id: score})

    redis_client.expire(redis_key, 900)


def get_popular_products():
    redis_key = "popular:products"
    products = redis_client.zrevrange(redis_key, 0, 9, withscores=True)
    if not products:
        return []
    return [
        {"product_id": int(product_id), "rating": score}
        for product_id, score in products
    ]
