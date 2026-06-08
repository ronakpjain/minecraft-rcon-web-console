FROM python:3.12-alpine
WORKDIR /app
RUN pip install --no-cache-dir flask gunicorn mcrcon
COPY app.py /app/app.py
EXPOSE 8080
CMD ["gunicorn", "-b", "0.0.0.0:8080", "app:app"]
