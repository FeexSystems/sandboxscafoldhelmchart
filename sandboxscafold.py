import os
import zipfile

# Define the project structure
project_name = "sandbox-skaffold"
base_path = f"/mnt/data/{project_name}"

# File structure
files = {
    "skaffold.yaml": """apiVersion: skaffold/v4beta6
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
        chartPath: ./charts/sandbox
        setValues:
          payment-service.image.repository: payment-service
          payment-service.image.tag: dev
portForward:
  - resourceType: service
    resourceName: payment-service
    namespace: default
    port: 80
    localPort: 8080
""",
    "payment-service/Dockerfile": """FROM node:18-alpine
WORKDIR /app
COPY package*.json ./
RUN npm install
COPY . .
CMD ["node", "server.js"]
""",
    "payment-service/package.json": """{
  "name": "payment-service",
  "version": "1.0.0",
  "main": "server.js",
  "dependencies": {
    "express": "^4.18.2",
    "pg": "^8.11.1",
    "kafkajs": "^2.2.4"
  }
}
""",
    "payment-service/server.js": """const express = require('express');
const { Client } = require('pg');
const { Kafka } = require('kafkajs');

const app = express();
const port = process.env.PORT || 3000;

// Postgres connection
const pgClient = new Client({
  host: process.env.POSTGRES_HOST || 'postgres',
  user: process.env.POSTGRES_USER || 'user',
  password: process.env.POSTGRES_PASSWORD || 'password',
  database: process.env.POSTGRES_DB || 'payments',
});
pgClient.connect().catch(console.error);

// Kafka (Redpanda) connection
const kafka = new Kafka({
  clientId: 'payment-service',
  brokers: [(process.env.REDPANDA_BROKER || 'redpanda:9092')],
});
const producer = kafka.producer();
producer.connect().catch(console.error);

app.get('/', async (req, res) => {
  res.send('Payment Service Alive!');
});

app.get('/pay', async (req, res) => {
  try {
    await producer.send({
      topic: 'payments',
      messages: [{ value: 'New payment triggered' }],
    });
    res.json({ status: 'ok', msg: 'Payment event published' });
  } catch (err) {
    res.status(500).json({ status: 'error', error: err.message });
  }
});

app.listen(port, () => {
  console.log(`Payment service running on port ${port}`);
});
""",
    "charts/sandbox/Chart.yaml": """apiVersion: v2
name: sandbox
version: 0.1.0
dependencies: []
""",
    "charts/sandbox/values.yaml": """postgres:
  image: postgres:15
  username: user
  password: password
  database: payments

redpanda:
  image: docker.redpanda.com/vectorized/redpanda:v23.1.3

payment-service:
  image:
    repository: payment-service
    tag: dev
  service:
    port: 80
""",
    "charts/sandbox/templates/postgres.yaml": """apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: postgres-pvc
spec:
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 1Gi
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: postgres
spec:
  replicas: 1
  selector:
    matchLabels:
      app: postgres
  template:
    metadata:
      labels:
        app: postgres
    spec:
      containers:
      - name: postgres
        image: {{ .Values.postgres.image }}
        env:
        - name: POSTGRES_USER
          value: {{ .Values.postgres.username }}
        - name: POSTGRES_PASSWORD
          value: {{ .Values.postgres.password }}
        - name: POSTGRES_DB
          value: {{ .Values.postgres.database }}
        ports:
        - containerPort: 5432
        volumeMounts:
        - name: postgres-storage
          mountPath: /var/lib/postgresql/data
      volumes:
      - name: postgres-storage
        persistentVolumeClaim:
          claimName: postgres-pvc
---
apiVersion: v1
kind: Service
metadata:
  name: postgres
spec:
  ports:
    - port: 5432
  selector:
    app: postgres
""",
    "charts/sandbox/templates/redpanda.yaml": """apiVersion: apps/v1
kind: Deployment
metadata:
  name: redpanda
spec:
  replicas: 1
  selector:
    matchLabels:
      app: redpanda
  template:
    metadata:
      labels:
        app: redpanda
    spec:
      containers:
      - name: redpanda
        image: {{ .Values.redpanda.image }}
        command:
          - redpanda
          - start
          - --overprovisioned
          - --smp
          - "1"
          - --reserve-memory
          - 0M
          - --node-id
          - "0"
          - --check=false
        ports:
        - containerPort: 9092
---
apiVersion: v1
kind: Service
metadata:
  name: redpanda
spec:
  ports:
    - port: 9092
  selector:
    app: redpanda
""",
    "charts/sandbox/templates/payment-service.yaml": """apiVersion: apps/v1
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
        image: {{ .Values.payment-service.image.repository }}:{{ .Values.payment-service.image.tag }}
        env:
        - name: POSTGRES_HOST
          value: postgres
        - name: POSTGRES_USER
          value: {{ .Values.postgres.username }}
        - name: POSTGRES_PASSWORD
          value: {{ .Values.postgres.password }}
        - name: POSTGRES_DB
          value: {{ .Values.postgres.database }}
        - name: REDPANDA_BROKER
          value: redpanda:9092
        ports:
        - containerPort: 3000
---
apiVersion: v1
kind: Service
metadata:
  name: payment-service
spec:
  ports:
    - port: {{ .Values.payment-service.service.port }}
      targetPort: 3000
  selector:
    app: payment-service
"""
}

# Create directories and write files
for filepath, content in files.items():
    full_path = os.path.join(base_path, filepath)
    os.makedirs(os.path.dirname(full_path), exist_ok=True)
    with open(full_path, "w") as f:
        f.write(content)

# Create a zip file
zip_path = f"/mnt/data/{project_name}.zip"
with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
    for filepath in files.keys():
        full_path = os.path.join(base_path, filepath)
        zipf.write(full_path, arcname=os.path.join(project_name, filepath))

zip_path
