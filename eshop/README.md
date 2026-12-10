# eShop

Product API with FastAPI and SQLite.

```sh
pip install -r requirements.txt
python main.py     # API on http://127.0.0.1:8000, docs at /docs
```
and in another shell :
```sh
./frontend.sh      # terminal UI (needs curl and jq), starts the API if needed
```

Routes, under `/products`: `GET /` · `POST /new` · `GET /{id}` · `PUT /{id}/update` · `DELETE /{id}/delete` · `POST /buy`

`POST /new` with the name of an existing product (any case) only adds to its stock.
`POST /buy` with `{"name": "Mug", "stock": n}` removes n items from that product's stock, or answers 409 if fewer are left.

After changing a model, delete `eshop.db`: it is recreated at startup.
