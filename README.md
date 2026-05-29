# M2 — Docker Containerization

## Files काय करतात

```
docker/
├── Dockerfile               ← Backend image build करतो (multi-stage)
├── docker-compose.yml       ← Local development (DB पण येथे)
├── docker-compose.prod.yml  ← Production EC2 (RDS वापरतो)
├── .env.docker              ← Local dev environment values
├── .env.production.template ← Production values template (EC2 वर भर)
├── .gitignore
└── nginx/
    └── nginx.conf           ← Reverse proxy config
```

---

## Local Development — कसे run करायचे

### Step 1 — Files backend folder मध्ये copy करा

```
your-backend-repo/
├── apps/
├── core/
├── manage.py
├── requirements.txt
├── Dockerfile               ← copy here
├── docker-compose.yml       ← copy here
├── docker-compose.prod.yml  ← copy here
├── .env.docker              ← copy here (fill values)
├── .gitignore               ← copy here
└── nginx/
    └── nginx.conf           ← copy here
```

### Step 2 — Local env values भरा

`.env.docker` उघडा — values आधीच local साठी filled आहेत, काही बदल नाही लागत.

### Step 3 — Docker build + run

```bash
# पहिल्यांदा (build होते — थोडा वेळ लागतो)
docker compose up --build

# नंतर (build नाही — fast)
docker compose up

# Background मध्ये run करायचे असेल
docker compose up -d
```

### Step 4 — Test करा

```bash
# API test
curl http://localhost:80/api/v1/auth/

# Logs बघा
docker compose logs backend
docker compose logs celery_worker

# Container status
docker compose ps
```

### Step 5 — Stop करा

```bash
docker compose down          # containers थांबवा
docker compose down -v       # containers + volumes delete (fresh start)
```

---

## Production Deploy — EC2 वर

### Step 1 — EC2 ला SSH करा

```bash
ssh -i healthcare-dev-key.pem ubuntu@YOUR_EC2_PUBLIC_IP
```

### Step 2 — Production env file बनवा

```bash
# EC2 वर
nano .env.production
# .env.production.template मधील values भरा
```

### Step 3 — ECR login + image pull

```bash
# AWS ECR login (EC2 ला IAM role असल्याने password नाही लागत)
aws ecr get-login-password --region ap-south-1 | \
  docker login --username AWS --password-stdin YOUR_ECR_URL 

# Image pull
docker pull YOUR_ECR_URL/healthcare-dev-backend:latest
```

### Step 4 — Production run

```bash
ECR_IMAGE=YOUR_ECR_URL/healthcare-dev-backend:latest \
  docker compose -f docker-compose.prod.yml up -d
```

---

## Useful Docker Commands

```bash
# Running containers बघा
docker ps

# Specific container चे logs
docker logs healthcare_backend -f

# Container च्या आत जा (debugging)
docker exec -it healthcare_backend bash

# Django management commands
docker exec -it healthcare_backend python manage.py createsuperuser
docker exec -it healthcare_backend python manage.py shell

# Images बघा
docker images

# Unused images delete करा (disk space वाचवा)
docker image prune -f
```

---

## Next Module

M2 झाल्यावर → **M3: GitHub Actions CI/CD — Backend Pipeline**
