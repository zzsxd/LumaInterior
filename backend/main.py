from __future__ import annotations

import hashlib
import hmac
import json
import os
import secrets
import sqlite3
import urllib.parse
import urllib.request
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Optional

from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field


ROOT = Path(__file__).resolve().parent
DB_PATH = Path(os.getenv("DB_PATH", ROOT / "luma.db"))
SECRET = os.getenv("APP_SECRET", "luma-demo-secret").encode()

app = FastAPI(title="LŪMA Furniture API", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@contextmanager
def db():
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    try:
        yield connection
        connection.commit()
    finally:
        connection.close()


SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL,
  email TEXT UNIQUE NOT NULL,
  password_hash TEXT NOT NULL,
  role TEXT NOT NULL DEFAULT 'customer',
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS categories (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL,
  slug TEXT UNIQUE NOT NULL
);
CREATE TABLE IF NOT EXISTS products (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  category_id INTEGER NOT NULL REFERENCES categories(id),
  name TEXT NOT NULL,
  slug TEXT UNIQUE NOT NULL,
  description TEXT NOT NULL,
  price INTEGER NOT NULL,
  old_price INTEGER,
  stock INTEGER NOT NULL,
  sku TEXT UNIQUE NOT NULL,
  image TEXT NOT NULL,
  badge TEXT,
  rating REAL NOT NULL DEFAULT 5,
  color TEXT NOT NULL,
  material TEXT NOT NULL,
  room TEXT NOT NULL,
  active INTEGER NOT NULL DEFAULT 1,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS product_variants (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,
  name TEXT NOT NULL,
  value TEXT NOT NULL,
  price_delta INTEGER NOT NULL DEFAULT 0,
  stock INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS promos (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  code TEXT UNIQUE NOT NULL,
  discount INTEGER NOT NULL,
  min_amount INTEGER NOT NULL DEFAULT 0,
  active INTEGER NOT NULL DEFAULT 1,
  uses INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS orders (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  public_id TEXT UNIQUE NOT NULL,
  user_id INTEGER REFERENCES users(id),
  customer_name TEXT NOT NULL,
  email TEXT NOT NULL,
  phone TEXT NOT NULL,
  address TEXT NOT NULL,
  delivery TEXT NOT NULL,
  payment TEXT NOT NULL,
  status TEXT NOT NULL,
  subtotal INTEGER NOT NULL,
  discount INTEGER NOT NULL,
  delivery_cost INTEGER NOT NULL,
  total INTEGER NOT NULL,
  promo_code TEXT,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS order_items (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  order_id INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
  product_id INTEGER NOT NULL REFERENCES products(id),
  name TEXT NOT NULL,
  variant TEXT,
  quantity INTEGER NOT NULL,
  price INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS reviews (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  order_id INTEGER REFERENCES orders(id) ON DELETE SET NULL,
  rating INTEGER NOT NULL CHECK(rating BETWEEN 1 AND 5),
  comment TEXT NOT NULL,
  created_at TEXT NOT NULL,
  UNIQUE(product_id, user_id)
);
"""

PRODUCTS = [
    ("Диваны", "sofas", "Mira", "mira-sofa", "Модульный диван с глубокими посадочными местами и мягкой архитектурной формой.", 129900, 149900, 8, "LM-SF-101", "https://images.unsplash.com/photo-1555041469-a586c61ea9bc?auto=format&fit=crop&w=1400&q=85", "Бестселлер", 4.9, "Шалфей", "Букле", "Гостиная"),
    ("Кресла", "chairs", "Noma", "noma-chair", "Акцентное кресло с округлой спинкой. Обивка из фактурного букле.", 49900, None, 14, "LM-CH-204", "https://images.unsplash.com/photo-1567538096630-e0c55bd6374c?auto=format&fit=crop&w=1400&q=85", "New", 4.8, "Молочный", "Букле", "Гостиная"),
    ("Столы", "tables", "Aalto", "aalto-table", "Обеденный стол из массива дуба, рассчитанный на шесть персон.", 75900, None, 4, "LM-TB-310", "https://images.unsplash.com/photo-1615066390971-03e4e1c36ddf?auto=format&fit=crop&w=1400&q=85", None, 4.7, "Натуральный", "Дуб", "Столовая"),
    ("Освещение", "lighting", "Sola", "sola-lamp", "Скульптурный торшер с тёплым рассеянным светом и латунным основанием.", 28900, 34900, 21, "LM-LT-410", "https://images.unsplash.com/photo-1507473885765-e6ed057f782c?auto=format&fit=crop&w=1400&q=85", "-17%", 4.9, "Латунь", "Металл", "Гостиная"),
    ("Хранение", "storage", "Linea", "linea-sideboard", "Лаконичный комод с рифлёными фасадами и системой push-to-open.", 89900, None, 3, "LM-ST-512", "https://images.unsplash.com/photo-1595428774223-ef52624120d2?auto=format&fit=crop&w=1400&q=85", "Осталось 3", 4.6, "Орех", "Шпон", "Гостиная"),
    ("Кровати", "beds", "Linn", "linn-bed", "Кровать с мягким изголовьем, съёмным чехлом и ортопедическим основанием.", 109900, 124900, 6, "LM-BD-620", "https://images.unsplash.com/photo-1505693416388-ac5ce068fe85?auto=format&fit=crop&w=1400&q=85", "Выбор LŪMA", 5.0, "Песочный", "Лён", "Спальня"),
    ("Столы", "tables", "Tact", "tact-desk", "Компактный письменный стол для спокойного домашнего кабинета.", 55900, None, 9, "LM-TB-322", "https://images.unsplash.com/photo-1518455027359-f3f8164ba6bd?auto=format&fit=crop&w=1400&q=85", None, 4.8, "Тёмный дуб", "Дуб", "Кабинет"),
    ("Освещение", "lighting", "Halo", "halo-pendant", "Подвесной светильник из матового стекла с мягким ореолом.", 19900, None, 18, "LM-LT-422", "https://images.unsplash.com/photo-1540932239986-30128078f3c5?auto=format&fit=crop&w=1400&q=85", "New", 4.7, "Дымчатый", "Стекло", "Столовая"),
    ("Диваны", "sofas", "Oslo", "oslo-sofa", "Трёхместный диван на тонких дубовых опорах с высокой поддерживающей спинкой.", 114900, None, 11, "LM-SF-112", "https://images.unsplash.com/photo-1540574163026-643ea20ade25?auto=format&fit=crop&w=1400&q=85", "New", 4.8, "Серый", "Шерсть", "Гостиная"),
    ("Диваны", "sofas", "Cove", "cove-sofa", "Компактный двухместный диван с плавным силуэтом для небольших пространств.", 84900, 94900, 5, "LM-SF-124", "https://images.unsplash.com/photo-1586023492125-27b2c045efd7?auto=format&fit=crop&w=1400&q=85", "-11%", 4.6, "Терракотовый", "Велюр", "Гостиная"),
    ("Кресла", "chairs", "Faye", "faye-chair", "Низкое кресло для чтения с широкими подлокотниками и мягкой подушкой.", 42900, None, 12, "LM-CH-216", "https://images.unsplash.com/photo-1598300056393-4aac492f4344?auto=format&fit=crop&w=1400&q=85", None, 4.7, "Карамельный", "Велюр", "Гостиная"),
    ("Кресла", "chairs", "Arc", "arc-chair", "Лёгкое кресло из массива ясеня с плетёным сиденьем ручной работы.", 37900, 41900, 2, "LM-CH-228", "https://images.unsplash.com/photo-1506439773649-6e0eb8cfb237?auto=format&fit=crop&w=1400&q=85", "Осталось 2", 4.9, "Натуральный", "Ясень", "Кабинет"),
    ("Столы", "tables", "Nord", "nord-table", "Круглый обеденный стол с устойчивым центральным основанием и шпонированной столешницей.", 64900, None, 7, "LM-TB-334", "https://images.unsplash.com/photo-1577140917170-285929fb55b7?auto=format&fit=crop&w=1400&q=85", "Выбор LŪMA", 4.9, "Светлый дуб", "Шпон", "Столовая"),
    ("Столы", "tables", "Ponto", "ponto-coffee-table", "Низкий журнальный стол из травертина с выразительным природным рисунком.", 46900, None, 10, "LM-TB-346", "https://images.unsplash.com/photo-1532372320572-cda25653a694?auto=format&fit=crop&w=1400&q=85", None, 4.6, "Бежевый", "Травертин", "Гостиная"),
    ("Освещение", "lighting", "Alba", "alba-table-lamp", "Настольная лампа с керамическим основанием и льняным абажуром.", 14900, None, 24, "LM-LT-434", "https://images.unsplash.com/photo-1534073828943-f801091bb18c?auto=format&fit=crop&w=1400&q=85", "New", 4.8, "Молочный", "Керамика", "Спальня"),
    ("Освещение", "lighting", "Kumo", "kumo-pendant", "Воздушный подвес из рисовой бумаги для мягкого вечернего света.", 16900, 19900, 16, "LM-LT-446", "https://images.unsplash.com/photo-1513506003901-1e6a229e2d15?auto=format&fit=crop&w=1400&q=85", "-15%", 4.7, "Белый", "Бумага", "Спальня"),
    ("Хранение", "storage", "Runa", "runa-dresser", "Высокий комод с шестью вместительными ящиками и утопленными ручками.", 72900, None, 4, "LM-ST-524", "https://images.unsplash.com/photo-1558997519-83ea9252edf8?auto=format&fit=crop&w=1400&q=85", None, 4.8, "Тёмный орех", "Шпон", "Спальня"),
    ("Хранение", "storage", "Grid", "grid-shelving", "Открытый стеллаж с ритмичной сеткой полок для книг и любимых предметов.", 57900, None, 13, "LM-ST-536", "https://images.unsplash.com/photo-1594620302200-9a762244a156?auto=format&fit=crop&w=1400&q=85", None, 4.5, "Чёрный", "Металл", "Кабинет"),
    ("Кровати", "beds", "Mellow", "mellow-bed", "Парящая кровать с низким мягким основанием и широким изголовьем.", 119900, 139900, 5, "LM-BD-632", "https://images.unsplash.com/photo-1522771739844-6a9f6d5f14af?auto=format&fit=crop&w=1400&q=85", "-14%", 4.9, "Жемчужный", "Рогожка", "Спальня"),
    ("Кровати", "beds", "Arno", "arno-bed", "Кровать из массива дуба с лаконичным реечным изголовьем.", 96900, None, 8, "LM-BD-644", "https://images.unsplash.com/photo-1505693416388-ac5ce068fe85?auto=format&fit=crop&w=1400&q=85", None, 4.7, "Натуральный", "Дуб", "Спальня"),
]


def password_hash(password: str) -> str:
    return hashlib.sha256(f"luma:{password}".encode()).hexdigest()


def make_token(user_id: int, role: str) -> str:
    expires = int((datetime.now(timezone.utc) + timedelta(days=7)).timestamp())
    payload = f"{user_id}:{role}:{expires}"
    signature = hmac.new(SECRET, payload.encode(), hashlib.sha256).hexdigest()
    return f"{payload}:{signature}"


def read_token(value: Optional[str]) -> Optional[dict[str, Any]]:
    if not value or not value.startswith("Bearer "):
        return None
    try:
        user_id, role, expires, signature = value[7:].split(":")
        payload = f"{user_id}:{role}:{expires}"
        expected = hmac.new(SECRET, payload.encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(signature, expected) or int(expires) < datetime.now(timezone.utc).timestamp():
            return None
        return {"id": int(user_id), "role": role}
    except ValueError:
        return None


def current_user(authorization: Optional[str] = Header(default=None)) -> dict[str, Any]:
    token = read_token(authorization)
    if not token:
        raise HTTPException(401, "Войдите в аккаунт")
    with db() as conn:
        user = conn.execute("SELECT id, name, email, role, created_at FROM users WHERE id = ?", (token["id"],)).fetchone()
        if not user:
            raise HTTPException(401, "Пользователь не найден")
        return dict(user)


def admin_user(user: dict[str, Any] = Depends(current_user)) -> dict[str, Any]:
    if user["role"] != "admin":
        raise HTTPException(403, "Требуются права администратора")
    return user


def init_db():
    with db() as conn:
        conn.executescript(SCHEMA)
        now = datetime.now(timezone.utc).isoformat()
        categories: dict[str, int] = {}
        for name, slug in dict.fromkeys((row[0], row[1]) for row in PRODUCTS):
            conn.execute("INSERT OR IGNORE INTO categories(name, slug) VALUES (?, ?)", (name, slug))
            categories[slug] = conn.execute("SELECT id FROM categories WHERE slug = ?", (slug,)).fetchone()["id"]

        # Insert missing demo products on every startup. This doubles as a tiny,
        # idempotent data migration for databases created by earlier versions.
        for row in PRODUCTS:
            product_row = conn.execute("SELECT id FROM products WHERE slug = ?", (row[3],)).fetchone()
            if product_row:
                product_id = product_row["id"]
            else:
                cur = conn.execute(
                    """INSERT INTO products(category_id,name,slug,description,price,old_price,stock,sku,image,badge,rating,color,material,room,created_at)
                       VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (categories[row[1]],) + row[2:] + (now,),
                )
                product_id = cur.lastrowid

            if conn.execute("SELECT COUNT(*) FROM product_variants WHERE product_id = ?", (product_id,)).fetchone()[0] == 0:
                conn.executemany(
                    "INSERT INTO product_variants(product_id,name,value,price_delta,stock) VALUES (?,?,?,?,?)",
                    [
                        (product_id, "Размер", "Стандарт", 0, 5),
                        (product_id, "Размер", "Большой", 12000, 3),
                    ],
                )

        conn.executemany(
            "INSERT OR IGNORE INTO promos(code,discount,min_amount,active,uses) VALUES (?,?,?,?,?)",
            [("WELCOME10", 10, 30000, 1, 24), ("LUMA15", 15, 100000, 1, 8)],
        )
        conn.executemany(
            "INSERT OR IGNORE INTO users(name,email,password_hash,role,created_at) VALUES (?,?,?,?,?)",
            [
                ("Анна Морозова", "anna@example.com", password_hash("demo123"), "customer", now),
                ("Администратор", "admin@luma.ru", password_hash("admin123"), "admin", now),
                ("Мария Соколова", "maria@example.com", password_hash("demo123"), "customer", now),
            ],
        )

        if conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0] == 0:
            anna_id = conn.execute("SELECT id FROM users WHERE email = 'anna@example.com'").fetchone()["id"]
            # Seed two realistic orders for account history and analytics.
            seed_orders = [
                ("LM-24071", anna_id, "Анна Морозова", "anna@example.com", "+7 999 123-45-67", "Москва, ул. Ясная, 14", "Курьером", "Карта •• 4242", "Доставлен", 129900, 12990, 0, 116910, "WELCOME10", now, now),
                ("LM-24094", anna_id, "Анна Морозова", "anna@example.com", "+7 999 123-45-67", "Москва, ул. Ясная, 14", "Курьером", "Карта •• 4242", "В пути", 78800, 0, 1490, 80290, None, now, now),
            ]
            conn.executemany(
                """INSERT INTO orders(public_id,user_id,customer_name,email,phone,address,delivery,payment,status,subtotal,discount,delivery_cost,total,promo_code,created_at,updated_at)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                seed_orders,
            )
            mira_id = conn.execute("SELECT id FROM products WHERE slug = 'mira-sofa'").fetchone()["id"]
            noma_id = conn.execute("SELECT id FROM products WHERE slug = 'noma-chair'").fetchone()["id"]
            sola_id = conn.execute("SELECT id FROM products WHERE slug = 'sola-lamp'").fetchone()["id"]
            first_order_id = conn.execute("SELECT id FROM orders WHERE public_id = 'LM-24071'").fetchone()["id"]
            second_order_id = conn.execute("SELECT id FROM orders WHERE public_id = 'LM-24094'").fetchone()["id"]
            conn.executemany(
                "INSERT INTO order_items(order_id,product_id,name,variant,quantity,price) VALUES (?,?,?,?,?,?)",
                [
                    (first_order_id, mira_id, "Mira", "Стандарт", 1, 129900),
                    (second_order_id, noma_id, "Noma", "Молочный", 1, 49900),
                    (second_order_id, sola_id, "Sola", "Латунь", 1, 28900),
                ],
            )

        # A verified sample review keeps the storefront realistic while Anna's
        # demo account remains eligible to publish its own review for Mira.
        maria_id = conn.execute("SELECT id FROM users WHERE email = 'maria@example.com'").fetchone()["id"]
        mira_id = conn.execute("SELECT id FROM products WHERE slug = 'mira-sofa'").fetchone()["id"]
        sample_order = conn.execute("SELECT id FROM orders WHERE public_id = 'LM-24052'").fetchone()
        if not sample_order:
            cur = conn.execute(
                """INSERT INTO orders(public_id,user_id,customer_name,email,phone,address,delivery,payment,status,subtotal,discount,delivery_cost,total,promo_code,created_at,updated_at)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    "LM-24052", maria_id, "Мария Соколова", "maria@example.com", "+7 999 555-24-10",
                    "Москва, ул. Лесная, 7", "Курьером", "Карта •• 4242", "Доставлен",
                    129900, 0, 0, 129900, None, now, now,
                ),
            )
            sample_order_id = cur.lastrowid
            conn.execute(
                "INSERT INTO order_items(order_id,product_id,name,variant,quantity,price) VALUES (?,?,?,?,?,?)",
                (sample_order_id, mira_id, "Mira", "Стандарт", 1, 129900),
            )
        else:
            sample_order_id = sample_order["id"]
        conn.execute(
            """INSERT OR IGNORE INTO reviews(product_id,user_id,order_id,rating,comment,created_at)
               VALUES (?,?,?,?,?,?)""",
            (
                mira_id, maria_id, sample_order_id, 5,
                "Диван оказался ещё удобнее, чем в шоуруме. Ткань приятная, модули не разъезжаются, доставка прошла аккуратно.",
                now,
            ),
        )


init_db()


class AuthPayload(BaseModel):
    email: str
    password: str
    name: Optional[str] = None


class CartItem(BaseModel):
    product_id: int
    quantity: int = Field(ge=1, le=20)
    variant: Optional[str] = None


class PromoPayload(BaseModel):
    code: str
    subtotal: int


class OrderPayload(BaseModel):
    customer_name: str
    email: str
    phone: str
    address: str
    delivery: str = "Курьером"
    payment: str = "Тестовая карта"
    promo_code: Optional[str] = None
    items: list[CartItem]


class ProductPayload(BaseModel):
    name: str
    category_id: int
    description: str
    price: int = Field(gt=0)
    old_price: Optional[int] = None
    stock: int = Field(ge=0)
    sku: str
    image: str
    badge: Optional[str] = None
    color: str = "Натуральный"
    material: str = "Дерево"
    room: str = "Гостиная"
    active: bool = True


class StatusPayload(BaseModel):
    status: str


class ReviewPayload(BaseModel):
    rating: int = Field(ge=1, le=5)
    comment: str = Field(min_length=10, max_length=1000)


def product_dict(conn: sqlite3.Connection, row: sqlite3.Row) -> dict[str, Any]:
    item = dict(row)
    item["active"] = bool(item["active"])
    item["variants"] = [dict(x) for x in conn.execute("SELECT * FROM product_variants WHERE product_id = ?", (item["id"],))]
    review_stats = conn.execute(
        "SELECT COUNT(*) count, ROUND(AVG(rating), 1) rating FROM reviews WHERE product_id = ?",
        (item["id"],),
    ).fetchone()
    item["review_count"] = review_stats["count"]
    if review_stats["count"]:
        item["rating"] = review_stats["rating"]
    return item


@app.get("/api/health")
def health():
    return {"ok": True, "service": "luma-api"}


@app.get("/api/categories")
def categories():
    with db() as conn:
        return [dict(x) for x in conn.execute("SELECT c.*, COUNT(p.id) AS count FROM categories c LEFT JOIN products p ON p.category_id=c.id AND p.active=1 GROUP BY c.id")]


@app.get("/api/products")
def products(
    search: str = "",
    category: str = "",
    room: str = "",
    material: str = "",
    sort: str = "popular",
    include_inactive: bool = False,
):
    query = """SELECT p.*, c.name AS category, c.slug AS category_slug
               FROM products p JOIN categories c ON c.id=p.category_id WHERE 1=1"""
    args: list[Any] = []
    if not include_inactive:
        query += " AND p.active=1"
    if search:
        query += " AND (p.name LIKE ? OR p.description LIKE ? OR p.sku LIKE ?)"
        args += [f"%{search}%"] * 3
    if category:
        query += " AND c.slug=?"
        args.append(category)
    if room:
        query += " AND p.room=?"
        args.append(room)
    if material:
        query += " AND p.material=?"
        args.append(material)
    order = {"price_asc": "p.price ASC", "price_desc": "p.price DESC", "new": "p.id DESC"}.get(sort, "p.rating DESC")
    query += f" ORDER BY {order}"
    with db() as conn:
        return [product_dict(conn, row) for row in conn.execute(query, args)]


@app.get("/api/products/{slug}")
def product(slug: str):
    with db() as conn:
        row = conn.execute("""SELECT p.*, c.name AS category, c.slug AS category_slug
                              FROM products p JOIN categories c ON c.id=p.category_id WHERE p.slug=?""", (slug,)).fetchone()
        if not row:
            raise HTTPException(404, "Товар не найден")
        return product_dict(conn, row)


def review_access(conn: sqlite3.Connection, product_id: int, user_id: Optional[int]) -> dict[str, Any]:
    if not user_id:
        return {"can_review": False, "reason": "Войдите, чтобы оставить отзыв", "existing_review": None}
    existing = conn.execute(
        "SELECT id,rating,comment,created_at FROM reviews WHERE product_id=? AND user_id=?",
        (product_id, user_id),
    ).fetchone()
    if existing:
        return {"can_review": False, "reason": "Вы уже оставили отзыв", "existing_review": dict(existing)}
    delivered_order = conn.execute(
        """SELECT o.id FROM orders o JOIN order_items oi ON oi.order_id=o.id
           WHERE o.user_id=? AND oi.product_id=? AND o.status='Доставлен'
           ORDER BY o.id DESC LIMIT 1""",
        (user_id, product_id),
    ).fetchone()
    if delivered_order:
        return {"can_review": True, "reason": None, "existing_review": None, "order_id": delivered_order["id"]}
    return {
        "can_review": False,
        "reason": "Оставить отзыв можно после доставки товара",
        "existing_review": None,
    }


@app.get("/api/products/{product_id}/reviews")
def product_reviews(product_id: int, authorization: Optional[str] = Header(default=None)):
    token_user = read_token(authorization)
    with db() as conn:
        if not conn.execute("SELECT id FROM products WHERE id=?", (product_id,)).fetchone():
            raise HTTPException(404, "Товар не найден")
        rows = conn.execute(
            """SELECT r.id,r.rating,r.comment,r.created_at,u.name user_name,
               CASE WHEN r.order_id IS NOT NULL THEN 1 ELSE 0 END verified_purchase
               FROM reviews r JOIN users u ON u.id=r.user_id
               WHERE r.product_id=? ORDER BY r.id DESC""",
            (product_id,),
        ).fetchall()
        stats = conn.execute(
            "SELECT COUNT(*) count, ROUND(AVG(rating),1) rating FROM reviews WHERE product_id=?",
            (product_id,),
        ).fetchone()
        access = review_access(conn, product_id, token_user["id"] if token_user else None)
        return {
            "summary": {"count": stats["count"], "rating": stats["rating"]},
            "reviews": [{**dict(row), "verified_purchase": bool(row["verified_purchase"])} for row in rows],
            **access,
        }


@app.post("/api/products/{product_id}/reviews")
def create_review(product_id: int, payload: ReviewPayload, user: dict[str, Any] = Depends(current_user)):
    with db() as conn:
        if not conn.execute("SELECT id FROM products WHERE id=?", (product_id,)).fetchone():
            raise HTTPException(404, "Товар не найден")
        access = review_access(conn, product_id, user["id"])
        if access["existing_review"]:
            raise HTTPException(409, "Вы уже оставили отзыв на этот товар")
        if not access["can_review"]:
            raise HTTPException(403, access["reason"])
        cur = conn.execute(
            """INSERT INTO reviews(product_id,user_id,order_id,rating,comment,created_at)
               VALUES (?,?,?,?,?,?)""",
            (
                product_id, user["id"], access["order_id"], payload.rating,
                payload.comment.strip(), datetime.now(timezone.utc).isoformat(),
            ),
        )
        stats = conn.execute(
            "SELECT COUNT(*) count, ROUND(AVG(rating),1) rating FROM reviews WHERE product_id=?",
            (product_id,),
        ).fetchone()
        return {"id": cur.lastrowid, "summary": dict(stats)}


@app.post("/api/auth/login")
def login(payload: AuthPayload):
    with db() as conn:
        row = conn.execute("SELECT * FROM users WHERE lower(email)=lower(?)", (payload.email,)).fetchone()
        if not row or row["password_hash"] != password_hash(payload.password):
            raise HTTPException(401, "Неверный email или пароль")
        user = {key: row[key] for key in ("id", "name", "email", "role", "created_at")}
        return {"token": make_token(row["id"], row["role"]), "user": user}


@app.post("/api/auth/register")
def register(payload: AuthPayload):
    if not payload.name:
        raise HTTPException(422, "Укажите имя")
    with db() as conn:
        try:
            cur = conn.execute(
                "INSERT INTO users(name,email,password_hash,role,created_at) VALUES (?,?,?,?,?)",
                (payload.name, payload.email.lower(), password_hash(payload.password), "customer", datetime.now(timezone.utc).isoformat()),
            )
        except sqlite3.IntegrityError:
            raise HTTPException(409, "Аккаунт с таким email уже существует")
        user = {"id": cur.lastrowid, "name": payload.name, "email": payload.email.lower(), "role": "customer"}
        return {"token": make_token(cur.lastrowid, "customer"), "user": user}


@app.get("/api/me")
def me(user: dict[str, Any] = Depends(current_user)):
    return user


@app.post("/api/promos/validate")
def validate_promo(payload: PromoPayload):
    with db() as conn:
        promo = conn.execute("SELECT * FROM promos WHERE upper(code)=upper(?) AND active=1", (payload.code,)).fetchone()
        if not promo:
            raise HTTPException(404, "Промокод не найден")
        if payload.subtotal < promo["min_amount"]:
            raise HTTPException(400, f"Промокод действует от {promo['min_amount']:,} ₽".replace(",", " "))
        return {"code": promo["code"], "discount": promo["discount"], "amount": round(payload.subtotal * promo["discount"] / 100)}


def notify_telegram(order_id: str, total: int):
    token, chat_id = os.getenv("TELEGRAM_BOT_TOKEN"), os.getenv("TELEGRAM_CHAT_ID")
    if not token or not chat_id:
        return {"sent": False, "mode": "demo"}
    body = urllib.parse.urlencode({"chat_id": chat_id, "text": f"🪑 Новый заказ {order_id}\nСумма: {total:,} ₽".replace(",", " ")}).encode()
    try:
        urllib.request.urlopen(f"https://api.telegram.org/bot{token}/sendMessage", data=body, timeout=4)
        return {"sent": True, "mode": "live"}
    except Exception:
        return {"sent": False, "mode": "error"}


@app.post("/api/orders")
def create_order(payload: OrderPayload, authorization: Optional[str] = Header(default=None)):
    token_user = read_token(authorization)
    if not payload.items:
        raise HTTPException(422, "Корзина пуста")
    now = datetime.now(timezone.utc).isoformat()
    with db() as conn:
        subtotal = 0
        resolved = []
        for item in payload.items:
            product_row = conn.execute("SELECT id,name,price,stock FROM products WHERE id=? AND active=1", (item.product_id,)).fetchone()
            if not product_row:
                raise HTTPException(404, f"Товар {item.product_id} не найден")
            if product_row["stock"] < item.quantity:
                raise HTTPException(409, f"Недостаточно товара «{product_row['name']}»")
            subtotal += product_row["price"] * item.quantity
            resolved.append((product_row, item))
        discount, promo_code = 0, None
        if payload.promo_code:
            promo = conn.execute("SELECT * FROM promos WHERE upper(code)=upper(?) AND active=1", (payload.promo_code,)).fetchone()
            if promo and subtotal >= promo["min_amount"]:
                discount = round(subtotal * promo["discount"] / 100)
                promo_code = promo["code"]
                conn.execute("UPDATE promos SET uses=uses+1 WHERE id=?", (promo["id"],))
        delivery_cost = 0 if subtotal >= 100000 else 1490
        total = subtotal - discount + delivery_cost
        public_id = f"LM-{datetime.now().strftime('%y%m')}{secrets.randbelow(900) + 100}"
        cur = conn.execute(
            """INSERT INTO orders(public_id,user_id,customer_name,email,phone,address,delivery,payment,status,subtotal,discount,delivery_cost,total,promo_code,created_at,updated_at)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (public_id, token_user["id"] if token_user else None, payload.customer_name, payload.email, payload.phone, payload.address,
             payload.delivery, payload.payment, "Оплачен", subtotal, discount, delivery_cost, total, promo_code, now, now),
        )
        for product_row, item in resolved:
            conn.execute(
                "INSERT INTO order_items(order_id,product_id,name,variant,quantity,price) VALUES (?,?,?,?,?,?)",
                (cur.lastrowid, product_row["id"], product_row["name"], item.variant, item.quantity, product_row["price"]),
            )
            conn.execute("UPDATE products SET stock=stock-? WHERE id=?", (item.quantity, product_row["id"]))
    telegram = notify_telegram(public_id, total)
    return {"id": public_id, "status": "Оплачен", "total": total, "payment": {"status": "succeeded", "mode": "test"}, "telegram": telegram}


def orders_for(where: str = "", args: tuple = ()):
    with db() as conn:
        rows = conn.execute(f"SELECT * FROM orders {where} ORDER BY id DESC", args).fetchall()
        result = []
        for row in rows:
            item = dict(row)
            item["items"] = [dict(x) for x in conn.execute("SELECT * FROM order_items WHERE order_id=?", (row["id"],))]
            result.append(item)
        return result


@app.get("/api/orders/my")
def my_orders(user: dict[str, Any] = Depends(current_user)):
    return orders_for("WHERE user_id=?", (user["id"],))


@app.get("/api/admin/orders")
def admin_orders(_: dict[str, Any] = Depends(admin_user)):
    return orders_for()


@app.patch("/api/admin/orders/{order_id}/status")
def update_order_status(order_id: int, payload: StatusPayload, _: dict[str, Any] = Depends(admin_user)):
    allowed = {"Новый", "Оплачен", "В сборке", "В пути", "Доставлен", "Отменён"}
    if payload.status not in allowed:
        raise HTTPException(422, "Недопустимый статус")
    with db() as conn:
        if not conn.execute("SELECT id FROM orders WHERE id=?", (order_id,)).fetchone():
            raise HTTPException(404, "Заказ не найден")
        conn.execute("UPDATE orders SET status=?,updated_at=? WHERE id=?", (payload.status, datetime.now(timezone.utc).isoformat(), order_id))
    return {"ok": True, "status": payload.status}


@app.post("/api/admin/products")
def create_product(payload: ProductPayload, _: dict[str, Any] = Depends(admin_user)):
    slug = "".join(ch.lower() if ch.isalnum() else "-" for ch in payload.name).strip("-") + f"-{secrets.randbelow(999)}"
    with db() as conn:
        cur = conn.execute(
            """INSERT INTO products(category_id,name,slug,description,price,old_price,stock,sku,image,badge,rating,color,material,room,active,created_at)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (payload.category_id, payload.name, slug, payload.description, payload.price, payload.old_price, payload.stock, payload.sku,
             payload.image, payload.badge, 5, payload.color, payload.material, payload.room, int(payload.active), datetime.now(timezone.utc).isoformat()),
        )
        return {"id": cur.lastrowid, "slug": slug}


@app.put("/api/admin/products/{product_id}")
def update_product(product_id: int, payload: ProductPayload, _: dict[str, Any] = Depends(admin_user)):
    with db() as conn:
        conn.execute(
            """UPDATE products SET category_id=?,name=?,description=?,price=?,old_price=?,stock=?,sku=?,image=?,badge=?,color=?,material=?,room=?,active=?
               WHERE id=?""",
            (payload.category_id, payload.name, payload.description, payload.price, payload.old_price, payload.stock, payload.sku,
             payload.image, payload.badge, payload.color, payload.material, payload.room, int(payload.active), product_id),
        )
    return {"ok": True}


@app.get("/api/admin/promos")
def admin_promos(_: dict[str, Any] = Depends(admin_user)):
    with db() as conn:
        return [dict(x) for x in conn.execute("SELECT * FROM promos ORDER BY id DESC")]


@app.get("/api/admin/analytics")
def analytics(_: dict[str, Any] = Depends(admin_user)):
    with db() as conn:
        summary = conn.execute(
            """SELECT COUNT(*) orders_count, COALESCE(SUM(total),0) revenue,
               COALESCE(AVG(total),0) avg_order, COUNT(DISTINCT user_id) customers
               FROM orders WHERE status != 'Отменён'"""
        ).fetchone()
        top = [dict(x) for x in conn.execute(
            """SELECT oi.name, SUM(oi.quantity) quantity, SUM(oi.price*oi.quantity) revenue
               FROM order_items oi JOIN orders o ON o.id=oi.order_id WHERE o.status!='Отменён'
               GROUP BY oi.name ORDER BY revenue DESC LIMIT 5"""
        )]
        low_stock = [dict(x) for x in conn.execute("SELECT id,name,sku,stock FROM products WHERE stock <= 5 ORDER BY stock")]
        statuses = [dict(x) for x in conn.execute("SELECT status,COUNT(*) count FROM orders GROUP BY status")]
        # Deterministic display series, ending in current database revenue.
        revenue = summary["revenue"]
        series = [
            {"label": label, "value": round(revenue * factor)}
            for label, factor in zip(["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"], [.08, .12, .1, .16, .14, .2, .2])
        ]
        return {"summary": dict(summary), "top_products": top, "low_stock": low_stock, "statuses": statuses, "series": series}
