from fastapi import FastAPI

app = FastAPI()

@app.get("/")
def home():
    return {"message": "Python application is running", "version": "v2"}

@app.get("/health")
def health():
    return {"status": "healthy"}
