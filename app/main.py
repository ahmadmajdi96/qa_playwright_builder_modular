from fastapi import FastAPI
from app.api.routes import router
from app.core.startup import on_startup

app = FastAPI(title="Async SQA Enhancer + Playwright API Testing Builder (Novita)")

app.include_router(router)

@app.on_event("startup")
def _startup() -> None:
    on_startup()
