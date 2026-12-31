# FastAPI Kubernetes Deployment

These manifests define the FastAPI namespace, Deployment, and Service. Keep
changes in Git and review them before applying them to the cluster. The
PostgreSQL Deployment, Service, PVC, storage class, and credentials are managed
separately and are not defined here.

## Check existing resources

Confirm the current resources and the Secret reference before applying:

```bash
kubectl get namespace ai-sre-lab
kubectl get deployment fastapi-incident-api -n ai-sre-lab
kubectl get service fastapi-service -n ai-sre-lab
kubectl get secret fastapi-db-credentials -n ai-sre-lab
kubectl describe secret fastapi-db-credentials -n ai-sre-lab
```

`kubectl describe secret` shows key names and sizes, not Secret values. Confirm
that `database-url` is listed. Do not print or commit Secret values.

## Apply the manifests

Apply the namespace first, then the workload and Service:

```bash
kubectl apply -f k8s/namespace.yaml
kubectl apply -f k8s/deployment.yaml
kubectl apply -f k8s/service.yaml
```

The namespace manifest is safe to apply to the existing namespace. It does not
define or change PostgreSQL or its storage.

## Verify rollout and health

Check that the Deployment rolled out and the pod is ready:

```bash
kubectl rollout status deployment/fastapi-incident-api -n ai-sre-lab
kubectl get pods -n ai-sre-lab -l app=fastapi-incident-api -o wide
```

Forward a local port to the Service (use a free local port; this example uses
8001):

```bash
kubectl port-forward service/fastapi-service 8001:8000 -n ai-sre-lab
```

In another terminal, check liveness and database readiness:

```bash
curl --fail http://127.0.0.1:8001/health
curl --fail http://127.0.0.1:8001/ready
```

`/health` is the liveness check and reports whether the application process is
responding. `/ready` checks PostgreSQL connectivity; Kubernetes stops routing
traffic to the pod when that endpoint returns HTTP 503.

## Troubleshooting

```bash
kubectl describe deployment fastapi-incident-api -n ai-sre-lab
kubectl describe pod <pod-name> -n ai-sre-lab
kubectl logs deployment/fastapi-incident-api -n ai-sre-lab -c fastapi --tail=100
kubectl get events -n ai-sre-lab --sort-by=.lastTimestamp
kubectl rollout status deployment/fastapi-incident-api -n ai-sre-lab
```

If the pod is not ready, check that the Secret exists with the expected key,
that PostgreSQL is reachable through `postgres-service`, and that application
logs do not report a database startup error. Do not include Secret values in
logs, tickets, or Git.

## Git and deployment behavior

Commit reviewed manifest changes to Git so the desired cluster configuration is
traceable and reproducible. The Docker image contains the application and its
runtime dependencies; the Kubernetes Deployment selects the image and configures
runtime concerns such as replicas, resources, probes, ports, and Secret
references.

After the namespace exists, the manifests can also be reapplied together with
`kubectl apply -f k8s/`. Because `deployment.yaml` declares the readiness probe
as `/ready`, future applies retain that desired probe configuration rather than
depending on a one-off manual patch.
