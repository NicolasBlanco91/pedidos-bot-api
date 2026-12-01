import os

# Defaults work for running locally against the Mongo container; docker-compose overrides them.
MONGO_URL = os.getenv("MONGO_URL", "mongodb://localhost:27017")
DB_NAME = os.getenv("DB_NAME", "pedidos")
