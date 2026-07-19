from fastapi import FastAPI
from dotenv import load_dotenv
from router import message_router

load_dotenv(override=True)

app = FastAPI()
app.include_router(message_router)

