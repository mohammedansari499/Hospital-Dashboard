Hospital Dashboard (Kubernetes Deployment)

A containerized full-stack Hospital Dashboard application deployed on a multi-node Kubernetes (kind) cluster running on an AWS EC2 Ubuntu instance.

Overview

This project demonstrates deploying a three-tier containerized web application to Kubernetes with persistent storage, internal service discovery, and reverse-proxy routing:

Frontend: Nginx web server (mohammedansari01/hospital-frontend:v1) serving the static dashboard UI and reverse-proxying /api/ requests to the backend service.

Backend: Python/Flask REST API (mohammedansari01/hospital-backend:v1) handling hospital data operations.

Database: SQLite persisted on a 1Gi PersistentVolumeClaim (hospital-data) backed by the standard (rancher.io/local-path) StorageClass.

Infrastructure: 3-node kind Kubernetes cluster (1 control-plane, 2 workers) running on Ubuntu 26.04 LTS (AWS EC2).

Architecture

Client Browser (:8080)
       │
       ▼
kubectl port-forward / Ingress
       │
       ▼
┌─────────────────────┐
│   frontend-svc:80   │  (Nginx UI + /api/ reverse proxy)
└──────────┬──────────┘
           │  CoreDNS: backend-svc.default.svc.cluster.local:5000
           ▼
┌─────────────────────┐
│   backend-svc:5000  │  (Python / Flask API)
└──────────┬──────────┘
           │
           ▼
┌─────────────────────┐
│  PVC: hospital-data │  (SQLite persistent storage - 1Gi RWO)
└─────────────────────┘


Prerequisites

AWS EC2 Ubuntu instance with inbound security group rules open for SSH (22) and application access (8080 / 80).

docker, kubectl, and kind installed.

A running multi-node kind cluster (cluster-config.yaml with 1 control-plane and 2 worker nodes) and a default local-path StorageClass.

Deployment Steps

1. Clone the Repository & Verify Images

git clone https://github.com/mohammedansari499/Hospital-Dashboard.git
cd Hospital-Dashboard
grep -rn "image:" k8s/


Confirm the manifests reference the published Docker Hub images (mohammedansari01/hospital-backend:v1 and mohammedansari01/hospital-frontend:v1).

2. Install the NGINX Ingress Controller (Optional)

kubectl apply -f https://raw.githubusercontent.com/kubernetes/ingress-nginx/main/deploy/static/provider/kind/deploy.yaml


3. Apply Kubernetes Manifests

Deploy the SQLite PVC, backend deployment/service, frontend deployment/service, and ingress rules:

kubectl apply -f k8s/backend.yaml -f k8s/frontend.yaml -f k8s/ingress.yaml


4. Configure Nginx Upstream Routing for Kubernetes

Because the default Docker Compose Nginx configuration points to http://backend instead of the Kubernetes Service name (backend-svc), create a ConfigMap with Kubernetes CoreDNS resolution and patch the frontend deployment:

cat <<'EOF' > /tmp/frontend-nginx.conf
server {
    listen 80;

    location / {
        root /usr/share/nginx/html;
        index index.html;
        try_files $uri $uri/ /index.html;
    }

    location /api/ {
        resolver 10.96.0.10 valid=10s;
        set $backend_upstream http://backend-svc.default.svc.cluster.local:5000;
        proxy_pass $backend_upstream;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
EOF

kubectl create configmap frontend-nginx-conf \
  --from-file=default.conf=/tmp/frontend-nginx.conf \
  --dry-run=client -o yaml | kubectl apply -f -

kubectl patch deployment frontend --type='json' -p='[
  {"op":"add","path":"/spec/template/spec/volumes","value":[
    {"name":"nginx-conf","configMap":{"name":"frontend-nginx-conf","items":[{"key":"default.conf","path":"default.conf"}]}}
  ]},
  {"op":"add","path":"/spec/template/spec/containers/0/volumeMounts","value":[
    {"name":"nginx-conf","mountPath":"/etc/nginx/conf.d/default.conf","subPath":"default.conf","readOnly":true}
  ]}
]'

kubectl rollout status deployment/frontend --timeout=120s


5. Verify Pods, Storage, and Services

kubectl get pods,pvc,svc,ingress


Ensure both backend and frontend pods are 1/1 Running and hospital-data is Bound.

6. Expose and Test the Application

If another service (such as Jenkins) is occupying port 8080, stop it or use an alternate local port:

# Free port 8080 if occupied by Jenkins
sudo systemctl stop jenkins

# Forward external traffic on port 8080 to frontend-svc
kubectl port-forward --address 0.0.0.0 svc/frontend-svc 8080:80


Verify both the UI and API endpoints:

curl -i http://<EC2-PUBLIC-IP>:8080/
curl -i http://<EC2-PUBLIC-IP>:8080/api/data


Troubleshooting Notes

Frontend CrashLoopBackOff (host not found in upstream "backend"): Resolved by overriding /etc/nginx/conf.d/default.conf via the frontend-nginx-conf ConfigMap so Nginx resolves backend-svc.default.svc.cluster.local:5000 dynamically through CoreDNS (10.96.0.10).

Port 8080 Conflict (bind: address already in use): Jenkins (jenkins.war) was bound to *:8080 on the EC2 host. Stopping jenkins.service freed port 8080 for kubectl port-forward --address 0.0.0.0.