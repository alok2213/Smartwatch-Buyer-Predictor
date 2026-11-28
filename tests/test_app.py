import io
import math
import pytest
from app import create_app


@pytest.fixture(scope="module")
def client():
    return create_app().test_client()


@pytest.mark.parametrize("path", ["/", "/predict", "/batch", "/campaign", "/segments", "/customers", "/model", "/insights",
                                  "/healthz", "/api/overview", "/api/segments", "/api/model", "/template.csv"])
def test_pages_ok(client, path):
    assert client.get(path).status_code == 200


def test_unknown_page(client):
    assert client.get("/nope").status_code == 404


def test_predict_ordering(client):
    hi = client.post("/api/predict", json={"gender": "Male", "age": 23, "affluence": 14, "visits3m": 8, "loyalty": "Silver"}).get_json()
    lo = client.post("/api/predict", json={"gender": "Female", "age": 50, "affluence": 7, "visits3m": 5, "loyalty": "Gold"}).get_json()
    assert hi["p"] > 0.7 > 0.2 > lo["p"] and hi["tier"] == "Prime"
    total = sum(c["logodds"] for c in hi["contributions"])
    assert abs(1 / (1 + 2.718281828 ** -(total + math.log(hi["base_p"] / (1 - hi["base_p"])))) - hi["p"]) < 1e-3


def test_predict_blank_age_and_validation(client):
    ok = client.post("/api/predict", json={"gender": "Not recorded", "age": "", "affluence": 8, "visits3m": 5, "loyalty": "Tin"})
    assert ok.status_code == 200 and ok.get_json()["prepared"]["age_missing"] == 1
    assert client.post("/api/predict", json={"gender": "X", "affluence": 8, "visits3m": 5}).status_code == 400
    assert client.post("/api/predict", json={"gender": "Male", "affluence": 99, "visits3m": 5}).status_code == 400


def test_roi_matches_notebook(client):
    r = client.post("/api/roi", json={"cost": 1.8, "profit": 112, "cap": 200000, "db_size": 500000, "rate": 2}).get_json()
    assert 92000 < r["main"]["contacts"] < 95000          # notebook 9: about 93,000
    assert client.post("/api/roi", json={"cost": 200, "profit": 112}).status_code == 400


def test_batch_roundtrip(client):
    csv = b"id,CustomerGender,CustAge,CustAfflGrade,Last3MVisit,LoyalClass\n1,Male,22,13,8,Silver\n2,,,9,6,Tin\n3,Female,48,7,4,Gold\n"
    r = client.post("/api/batch", data={"file": (io.BytesIO(csv), "x.csv"), "rate": "5"}, content_type="multipart/form-data")
    j = r.get_json(); assert r.status_code == 200 and j["rows"] == 3 and j["notes"]
    dl = client.get(f"/download/{j['token']}"); assert dl.status_code == 200 and b"contact_recommended" in dl.data
    bad = client.post("/api/batch", data={"file": (io.BytesIO(b"x"), "x.pdf")}, content_type="multipart/form-data")
    assert bad.status_code == 400


def test_customers_api_and_export(client):
    j = client.get("/api/customers?tier=Prime&size=10").get_json()
    assert j["total"] > 900 and len(j["rows"]) == 10 and j["buy_rate"] > 0.8
    assert client.get("/export/customers.csv?gender=Male").status_code == 200
