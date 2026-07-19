import os
import tempfile
import unittest

from fastapi.testclient import TestClient


TEMP_DIR = tempfile.TemporaryDirectory()
os.environ["DB_PATH"] = os.path.join(TEMP_DIR.name, "test.db")

from backend.main import app  # noqa: E402


class LumaApiSmokeTest(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    def login(self, email, password):
        response = self.client.post("/api/auth/login", json={"email": email, "password": password})
        self.assertEqual(response.status_code, 200)
        return {"Authorization": f"Bearer {response.json()['token']}"}

    def test_store_checkout_and_admin_flow(self):
        products = self.client.get("/api/products")
        self.assertEqual(products.status_code, 200)
        self.assertGreaterEqual(len(products.json()), 20)

        customer = self.login("anna@example.com", "demo123")
        reviews = self.client.get("/api/products/1/reviews", headers=customer)
        self.assertEqual(reviews.status_code, 200)
        self.assertTrue(reviews.json()["can_review"])
        self.assertEqual(reviews.json()["summary"]["count"], 1)

        review = self.client.post(
            "/api/products/1/reviews",
            headers=customer,
            json={"rating": 4, "comment": "Очень удобный диван, ткань выглядит красиво и легко чистится."},
        )
        self.assertEqual(review.status_code, 200)
        self.assertEqual(review.json()["summary"]["count"], 2)

        duplicate = self.client.post(
            "/api/products/1/reviews",
            headers=customer,
            json={"rating": 5, "comment": "Повторный отзыв не должен сохраниться в базе."},
        )
        self.assertEqual(duplicate.status_code, 409)

        undelivered = self.client.post(
            "/api/products/2/reviews",
            headers=customer,
            json={"rating": 5, "comment": "Этот заказ ещё не был доставлен покупателю."},
        )
        self.assertEqual(undelivered.status_code, 403)

        promo = self.client.post("/api/promos/validate", json={"code": "WELCOME10", "subtotal": 129900})
        self.assertEqual(promo.status_code, 200)
        self.assertEqual(promo.json()["discount"], 10)

        checkout = self.client.post(
            "/api/orders",
            headers=customer,
            json={
                "customer_name": "Анна Морозова",
                "email": "anna@example.com",
                "phone": "+7 999 123-45-67",
                "address": "Москва, ул. Ясная, 14",
                "delivery": "Курьером",
                "payment": "Тестовая карта",
                "promo_code": "WELCOME10",
                "items": [{"product_id": 1, "quantity": 1, "variant": "Стандарт"}],
            },
        )
        self.assertEqual(checkout.status_code, 200)
        self.assertEqual(checkout.json()["payment"]["status"], "succeeded")
        self.assertEqual(checkout.json()["telegram"]["mode"], "demo")

        orders = self.client.get("/api/orders/my", headers=customer)
        self.assertEqual(orders.status_code, 200)
        self.assertTrue(any(order["public_id"] == checkout.json()["id"] for order in orders.json()))

        admin = self.login("admin@luma.ru", "admin123")
        dashboard = self.client.get("/api/admin/analytics", headers=admin)
        self.assertEqual(dashboard.status_code, 200)
        self.assertIn("revenue", dashboard.json()["summary"])

        all_orders = self.client.get("/api/admin/orders", headers=admin).json()
        created = next(order for order in all_orders if order["public_id"] == checkout.json()["id"])
        status = self.client.patch(
            f"/api/admin/orders/{created['id']}/status",
            headers=admin,
            json={"status": "В сборке"},
        )
        self.assertEqual(status.status_code, 200)
        self.assertEqual(status.json()["status"], "В сборке")


if __name__ == "__main__":
    unittest.main()
