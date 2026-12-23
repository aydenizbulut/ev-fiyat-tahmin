# 1) Resmi, hafif Python imaji
FROM python:3.12-slim

# 2) Python'un .pyc yazmamasi ve loglari aninda basmasi
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8080

WORKDIR /app

# 3) Once sadece bagimliliklar: kod degisse bile bu katman onbellekten gelir
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 4) Uygulama kodu
COPY . .

# 5) Model, imaj olusturulurken (build) egitilir -> konteyner acilinca hazir
RUN python train_model.py

# 6) Guvenlik: root olmayan kullanici
RUN useradd --create-home appuser && chown -R appuser /app
USER appuser

EXPOSE 8080

# 7) 0.0.0.0 ve ortam degiskenindeki PORT'u dinle (bulut platformlari PORT'u kendisi verir)
CMD ["sh", "-c", "exec gunicorn --bind 0.0.0.0:${PORT} --workers 2 --timeout 60 app:app"]
