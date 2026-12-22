FROM mirror.gcr.io/library/python:3.12-slim
RUN pip install --no-cache-dir kafka-python==2.2.15
COPY consumer.py .
CMD ["python", "consumer.py"]