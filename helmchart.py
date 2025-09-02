import os
import zipfile

# Define the folder structure for sandbox-skaffold
base_dir = "/mnt/data/sandbox-skaffold"
os.makedirs(base_dir, exist_ok=True)

# Helm chart structure for sandbox (Redpanda, Postgres, payment-service)
chart_dir = os.path.join(base_dir, "charts/sandbox")
templates_dir = os.path.join(chart_dir, "templates")
os.makedirs(templates_dir, exist_ok=True)

# Chart.yaml
chart_yaml = """apiVersion: v2
name: sandbox
description: A Helm chart for sandbox (Redpanda, Postgres, payment-service)
version: 0.1.0
appVersion: "1.0"
"""

# values.yaml
values_yaml = """replicaCount: 1

image:
  repository: payment-service
  tag: latest
  pullPolicy: IfNotPresent

service:
  type: ClusterIP
  port: 8080

postgres:
  image: postgres:14
  username: postgres
  password: postgres
  database: payments

redpanda:
  image: vectorized/redpanda:latest
"""

# deployment.yaml for payment-service
deployment_yaml = """apiVersion: apps/v1
kind: Deployment
metadata:
  name: payment-service
spec:
  replicas: 1
  selector:
    matchLabels:
      app: payment-service
  template:
    metadata:
      labels:
        app: payment-service
    spec:
      containers:
        - name: payment-service
          image: payment-service:latest
          ports:
            - containerPort: 8080
          env:
            - name: DATABASE_URL
              value: "postgresql://postgres:postgres@postgres:5432/payments"
            - name: REDPANDA_BROKER
              value: "redpanda:9092"
"""

# service.yaml for payment-service
service_yaml = """apiVersion: v1
kind: Service
metadata:
  name: payment-service
spec:
  selector:
    app: payment-service
  ports:
    - protocol: TCP
      port: 8080
      targetPort: 8080
"""

# postgres.yaml
postgres_yaml = """apiVersion: v1
kind: Pod
metadata:
  name: postgres
  labels:
    app: postgres
spec:
  containers:
    - name: postgres
      image: postgres:14
      env:
        - name: POSTGRES_USER
          value: postgres
        - name: POSTGRES_PASSWORD
          value: postgres
        - name: POSTGRES_DB
          value: payments
      ports:
        - containerPort: 5432
---
apiVersion: v1
kind: Service
metadata:
  name: postgres
spec:
  selector:
    app: postgres
  ports:
    - port: 5432
      targetPort: 5432
"""

# redpanda.yaml
redpanda_yaml = """apiVersion: v1
kind: Pod
metadata:
  name: redpanda
  labels:
    app: redpanda
spec:
  containers:
    - name: redpanda
      image: vectorized/redpanda:latest
      args: ["redpanda", "start"]
      ports:
        - containerPort: 9092
---
apiVersion: v1
kind: Service
metadata:
  name: redpanda
spec:
  selector:
    app: redpanda
  ports:
    - port: 9092
      targetPort: 9092
"""

# skaffold.yaml
skaffold_yaml = """apiVersion: skaffold/v2beta29
kind: Config
metadata:
  name: sandbox
build:
  artifacts:
    - image: payment-service
      context: ./payment-service
      docker:
        dockerfile: Dockerfile
deploy:
  helm:
    releases:
      - name: sandbox
        chartPath: charts/sandbox
        valuesFiles:
          - charts/sandbox/values.yaml
"""

# Dockerfile for payment-service
dockerfile = """FROM node:18-alpine
WORKDIR /app
COPY package*.json ./
RUN npm install
COPY . .
CMD ["npm", "start"]
"""

# Minimal package.json for payment-service
package_json = """{
  "name": "payment-service",
  "version": "1.0.0",
  "main": "index.js",
  "scripts": {
    "start": "node index.js"
  },
  "dependencies": {
    "express": "^4.18.2",
    "pg": "^8.7.3",
    "kafkajs": "^2.2.4"
  }
}
"""

# index.js for payment-service
index_js = """const express = require('express');
const { Client } = require('pg');
const { Kafka } = require('kafkajs');

const app = express();
app.use(express.json());

const client = new Client({ connectionString: process.env.DATABASE_URL });
client.connect();

const kafka = new Kafka({ brokers: [process.env.REDPANDA_BROKER] });
const producer = kafka.producer();
producer.connect();

app.post('/pay', async (req, res) => {
  const { userId, amount } = req.body;
  await client.query('INSERT INTO payments(user_id, amount) VALUES($1, $2)', [userId, amount]);
  await producer.send({ topic: 'payments', messages: [{ value: JSON.stringify({ userId, amount }) }] });
  res.send({ status: 'success' });
});

app.listen(8080, () => console.log('Payment-service running on port 8080'));
"""

# Write files to directory
files = {
    os.path.join(chart_dir, "Chart.yaml"): chart_yaml,
    os.path.join(chart_dir, "values.yaml"): values_yaml,
    os.path.join(templates_dir, "deployment.yaml"): deployment_yaml,
    os.path.join(templates_dir, "service.yaml"): service_yaml,
    os.path.join(templates_dir, "postgres.yaml"): postgres_yaml,
    os.path.join(templates_dir, "redpanda.yaml"): redpanda_yaml,
    os.path.join(base_dir, "skaffold.yaml"): skaffold_yaml,
}

# Create payment-service directory
payment_service_dir = os.path.join(base_dir, "payment-service")
os.makedirs(payment_service_dir, exist_ok=True)
files[os.path.join(payment_service_dir, "Dockerfile")] = dockerfile
files[os.path.join(payment_service_dir, "package.json")] = package_json
files[os.path.join(payment_service_dir, "index.js")] = index_js

# Write all files
for path, content in files.items():
    with open(path, "w") as f:
        f.write(content)

# Zip the folder
zip_path = "/mnt/data/sandbox-skaffold.zip"
with zipfile.ZipFile(zip_path, "w") as zf:
    for root, _, filenames in os.walk(base_dir):
        for filename in filenames:
            abs_path = os.path.join(root, filename)
            rel_path = os.path.relpath(abs_path, base_dir)
            zf.write(abs_path, rel_path)

zip_path
