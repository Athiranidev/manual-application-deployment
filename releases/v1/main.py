from fastapi import FastAPI

app = FastAPI()

@app.get("/")
def home():
    return {"message": "Python application is running"}

@app.get("/health")
def health():
    return {"status": "healthy"}
