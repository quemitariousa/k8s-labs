## Отчет
### Часть 1. Изучение основ Helm

Установка Helm CLI на рабочую машину: `sudo pacman install helm`

### Часть 2. Подготовка Kubernetes для работы с собственными сертификатами

Было сделано в предыдущей лабораторной

```
lera@lab-k8s:~$ microk8s kubectl describe secret labs-tls-secret
Name:         labs-tls-secret
Namespace:    default
Labels:       <none>
Annotations:  <none>

Type:  kubernetes.io/tls

Data
====
tls.crt:  2273 bytes
tls.key:  3272 bytes
```

### Часть 3. Установка Harbor Registry

Установка Helm на ВМ №1:
```
lera@lab-k8s:~$ curl https://raw.githubusercontent.com/helm/helm/main/scripts/get-helm-3 | bash
Downloading https://get.helm.sh/helm-v3.19.2-linux-amd64.tar.gz
Verifying checksum... Done.
Preparing to install helm into /usr/local/bin
helm installed into /usr/local/bin/helm
```

Добавление публичного Helm репозитория Harbor:
```
lera@lab-k8s:~$ helm repo add harbor https://helm.goharbor.io
"harbor" has been added to your repositories

lera@lab-k8s:~$ helm repo update
Hang tight while we grab the latest from your chart repositories...
...Successfully got an update from the "harbor" chart repository
Update Complete. ⎈Happy Helming!⎈
```

Проверка IngressClass и StorageClass в кластере:
```
lera@lab-k8s:~$ microk8s kubectl get ingressclass
NAME     CONTROLLER             PARAMETERS   AGE
nginx    k8s.io/ingress-nginx   <none>       23h
public   k8s.io/ingress-nginx   <none>       23h

lera@lab-k8s:~$ microk8s kubectl get storageclass
NAME                          PROVISIONER            RECLAIMPOLICY   VOLUMEBINDINGMODE      ALLOWVOLUMEEXPANSION   AGE
microk8s-hostpath (default)   microk8s.io/hostpath   Delete          WaitForFirstConsumer   false                  23h
```

Подготовка конфигурационного файла `harbor-values.yaml`:
```yaml
expose:
  type: ingress
  tls:
    enabled: true
    certSource: secret
    secret:
      secretName: "labs-tls-secret"
      notarySecretName: "labs-tls-secret"
  ingress:
    hosts:
      core: harbor.k8s.labs.itmo.loc
      notary: notary.k8s.labs.itmo.loc
    className: public
    annotations:
      nginx.ingress.kubernetes.io/ssl-redirect: "true"
      nginx.ingress.kubernetes.io/proxy-body-size: "0"

externalURL: https://harbor.k8s.labs.itmo.loc

persistence:
  enabled: true
  resourcePolicy: "keep"
  persistentVolumeClaim:
    registry:
      storageClass: "microk8s-hostpath"
      size: 5Gi
    chartmuseum:
      storageClass: "microk8s-hostpath"
      size: 5Gi
    jobservice:
      jobLog:
        storageClass: "microk8s-hostpath"
        size: 1Gi
      scanDataExports:
        storageClass: "microk8s-hostpath"
        size: 1Gi
    database:
      storageClass: "microk8s-hostpath"
      size: 1Gi
    redis:
      storageClass: "microk8s-hostpath"
      size: 1Gi
    trivy:
      storageClass: "microk8s-hostpath"
      size: 5Gi

harborAdminPassword: "Harbor12345"
```

Настройка kubeconfig для Helm и установка Harbor:
```
lera@lab-k8s:~$ microk8s config > ~/.kube/config
lera@lab-k8s:~$ helm install harbor harbor/harbor -f harbor-values.yaml -n default
NAME: harbor
LAST DEPLOYED: Mon Nov 24 17:13:13 2025
NAMESPACE: default
STATUS: deployed
REVISION: 1
TEST SUITE: None
NOTES:
Please wait for several minutes for Harbor deployment to complete.
Then you should be able to visit the Harbor portal at https://harbor.k8s.labs.itmo.loc
For more details, please visit https://github.com/goharbor/harbor
```

Проверка статуса подов Harbor:
```
lera@lab-k8s:~$ microk8s kubectl get pods -n default -l app=harbor
NAME                                 READY   STATUS    RESTARTS      AGE
harbor-core-66b8967c86-sc46h         1/1     Running   0             2m5s
harbor-database-0                    1/1     Running   0             2m5s
harbor-jobservice-6d744db555-b94w5   1/1     Running   2 (71s ago)   2m5s
harbor-portal-7bd5bbccfd-sczp8       1/1     Running   0             2m5s
harbor-redis-0                       1/1     Running   0             2m5s
harbor-registry-67df84d4c6-wnxhq     2/2     Running   0             2m5s
harbor-trivy-0                       1/1     Running   0             2m5s
```

![](20251124203436.png)

![](20251124203652.png)

### Часть 4. Развертывание векторной БД и Redis

Подготовка конфигурации Redis (`redis-values.yaml`):
```yaml
auth:
  enabled: false

master:
  persistence:
    enabled: true
    storageClass: "microk8s-hostpath"
    size: 1Gi

replica:
  replicaCount: 0
```

Установка Redis:
```
lera@lab-k8s:~$ helm install redis oci://registry-1.docker.io/bitnamicharts/redis -f redis-values.yaml -n default
Pulled: registry-1.docker.io/bitnamicharts/redis:24.0.0
Digest: sha256:37c82701781aa30de0dfe548416481fd27216751fcecfee1a68e8244ee2b9a3a
NAME: redis
LAST DEPLOYED: Mon Nov 24 17:38:52 2025
NAMESPACE: default
STATUS: deployed
REVISION: 1
CHART NAME: redis
CHART VERSION: 24.0.0
APP VERSION: 8.4.0
```

Проверка статуса Redis:
```
lera@lab-k8s:~$ microk8s kubectl get pods -n default -l app.kubernetes.io/name=redis
NAME             READY   STATUS    RESTARTS   AGE
redis-master-0   1/1     Running   0          47s

lera@lab-k8s:~$ microk8s kubectl get svc -n default -l app.kubernetes.io/name=redis
NAME             TYPE        CLUSTER-IP       EXTERNAL-IP   PORT(S)    AGE
redis-headless   ClusterIP   None             <none>        6379/TCP   8s
redis-master     ClusterIP   10.152.183.67    <none>        6379/TCP   8s
redis-replicas   ClusterIP   10.152.183.122   <none>        6379/TCP   8s
```

Установка Qdrant векторной БД:

Добавление репозитория Qdrant:
```
lera@lab-k8s:~$ helm repo add qdrant https://qdrant.github.io/qdrant-helm
"qdrant" has been added to your repositories

lera@lab-k8s:~$ helm repo update qdrant
Hang tight while we grab the latest from your chart repositories...
...Successfully got an update from the "qdrant" chart repository
Update Complete. ⎈Happy Helming!⎈
```

Подготовка конфигурации Qdrant (`qdrant-values.yaml`):
```yaml
replicaCount: 1

persistence:
  enabled: true
  storageClass: "microk8s-hostpath"
  size: 2Gi

config:
  cluster:
    enabled: false
```

Установка Qdrant:
```
lera@lab-k8s:~$ helm install qdrant qdrant/qdrant -f qdrant-values.yaml -n default
NAME: qdrant
LAST DEPLOYED: Mon Nov 24 17:45:04 2025
NAMESPACE: default
STATUS: deployed
REVISION: 1
NOTES:
Qdrant v1.16.0 has been deployed successfully.
```

### Часть 5. Разработка Web-приложения

- `GET /` - главная страница с информацией о всех доступных API эндпоинтах
- `GET /health` - проверка здоровья сервисов (Redis и Qdrant)

**Эндпоинты для работы с Redis:**
- `POST /cache/set` - сохранение данных в кеш
  - Параметры: `key` (строка), `value` (любой JSON), `ttl` (опционально, время жизни в секундах)
  - Пример запроса:
    ```json
    {
      "key": "user:123",
      "value": {"name": "John", "age": 30},
      "ttl": 3600
    }
    ```

- `GET /cache/get/<key>` - получение данных из кеша
  - Возвращает статус (hit/miss), значение и оставшийся TTL
  - Пример ответа:
    ```json
    {
      "status": "hit",
      "key": "user:123",
      "value": {"name": "John", "age": 30},
      "ttl": 3540
    }
    ```

- `GET /cache/stats` - статистика Redis
  - Возвращает: количество клиентов, использование памяти, статистику хитов/миссов, uptime

**Эндпоинты для работы с Qdrant:**
- `POST /vector/add` - добавление документа с векторным представлением
  - Параметры: `id` (число), `text` (строка), `metadata` (опциональный объект)
  - Пример запроса:
    ```json
    {
      "id": 1,
      "text": "Machine learning is a subset of AI",
      "metadata": {"category": "tech", "author": "admin"}
    }
    ```

- `POST /vector/search` - поиск похожих документов
  - Параметры: `query` (строка), `limit` (опционально, по умолчанию 5)
  - Возвращает список документов с оценками схожести (score)
  - Пример запроса:
    ```json
    {
      "query": "artificial intelligence",
      "limit": 3
    }
    ```

- `GET /vector/count` - получение количества документов в коллекции
  - Возвращает информацию о коллекции и количество векторов

- `GET /vector/get/<id>` - получение документа по ID
  - Возвращает текст, метаданные и время создания

Запуск тестов: `python test_app.py`

### Часть 6. Контейнеризация и публикация

Создан Dockerfile для контейнеризации Flask приложения.

**Dockerfile:**
```dockerfile
FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt

COPY app.py .

EXPOSE 5000

ENV FLASK_APP=app.py
ENV PYTHONUNBUFFERED=1

CMD ["gunicorn", "--bind", "0.0.0.0:5000", "--workers", "2", "--timeout", "60", "app:app"]
```

Установка Docker на ВМ №1:
```
lera@lab-k8s:~$ sudo snap install docker
docker 28.4.0 from Canonical** installed
```

Логин в Harbor registry:
```
lera@lab-k8s:~$ echo 'Harbor12345' | sudo docker login harbor.k8s.labs.itmo.loc --username admin --password-stdin
Login Succeeded
```

Сборка Docker образа:
```
lera@lab-k8s:~$ cd flask-app
lera@lab-k8s:~/flask-app$ sudo docker build -t harbor.k8s.labs.itmo.loc/public/flask-app:v1.0 .
#1 [internal] load build definition from Dockerfile
#1 transferring dockerfile: 318B done
#1 DONE 0.0s
...
#10 exporting to image
#10 writing image sha256:c0712bbeab574f33d0ca5edd20356920fc63c17bed727747185e1d097d519526
#10 naming to harbor.k8s.labs.itmo.loc/public/flask-app:v1.0
#10 DONE 1.1s
```

Публикация образа в Harbor:
```
lera@lab-k8s:~/flask-app$ sudo docker push harbor.k8s.labs.itmo.loc/public/flask-app:v1.0
The push refers to repository [harbor.k8s.labs.itmo.loc/public/flask-app]
144bcc489140: Pushed
82a8d8ade82f: Pushed
25391655f028: Pushed
6e7d13ffe335: Pushed
720ee7aae3ad: Pushed
655ff69eb9c8: Pushed
5c988eaa8862: Pushed
70a290c5e58b: Pushed
v1.0: digest: sha256:f7726227682c54371eeb726eeb4f872f7fea99bf701b5e8d50428366905dd575 size: 1992
```

Образ в веб интерфейсе

![](20251126152524.png)

### Часть 7. Создание Helm Chart

Инициализация структуры Helm chart:
```bash
mkdir -p flask-app-chart/{templates,charts}
touch flask-app-chart/{Chart.yaml,values.yaml,.helmignore}
```

Структура созданного chart:
```
flask-app-chart/
├── Chart.yaml
├── templates/
│   ├── configmap.yaml
│   ├── deployment.yaml
│   ├── ingress.yaml
│   ├── NOTES.txt
│   └── service.yaml
└── values.yaml
```

**Chart.yaml** - метаданные чарта:
```yaml
apiVersion: v2
name: flask-app
description: Flask application with Redis and Qdrant integration
type: application
version: 1.0.0
appVersion: "1.0"
```

**values.yaml** - параметры для параметризации:
```yaml
replicaCount: 2

image:
  repository: harbor.k8s.labs.itmo.loc/public/flask-app
  tag: v1.0
  pullPolicy: IfNotPresent

service:
  type: ClusterIP
  port: 5000

ingress:
  enabled: true
  className: public
  host: flask.k8s.labs.itmo.loc
  tls:
    enabled: true
    secretName: labs-tls-secret

config:
  redis:
    host: redis-master.default.svc.cluster.local
    port: 6379
  qdrant:
    host: qdrant.default.svc.cluster.local
    port: 6333

resources:
  limits:
    cpu: 500m
    memory: 512Mi
  requests:
    cpu: 250m
    memory: 256Mi
```

Упаковка Helm chart:
```
lera@lab-k8s:~$ helm package flask-app-chart/
Successfully packaged chart and saved it to: /home/lera/flask-app-1.0.0.tgz
```

Логин в Harbor для Helm:
```
lera@lab-k8s:~$ echo 'Harbor12345' | helm registry login harbor.k8s.labs.itmo.loc --username admin --password-stdin
Login Succeeded
```

Загрузка Helm chart в Harbor (OCI registry):
```
lera@lab-k8s:~$ helm push flask-app-1.0.0.tgz oci://harbor.k8s.labs.itmo.loc/public-helm
Pushed: harbor.k8s.labs.itmo.loc/public-helm/flask-app:1.0.0
Digest: sha256:5cf804bd2890e334a3a19365cfb386f153b5f2af6b368ba52c3b7f622aaabde5
```

Проверка загруженного chart:
```
lera@lab-k8s:~$ helm show chart oci://harbor.k8s.labs.itmo.loc/public-helm/flask-app --version 1.0.0
apiVersion: v2
appVersion: "1.0"
description: Flask application with Redis and Qdrant integration
name: flask-app
type: application
version: 1.0.0

Pulled: harbor.k8s.labs.itmo.loc/public-helm/flask-app:1.0.0
Digest: sha256:5cf804bd2890e334a3a19365cfb386f153b5f2af6b368ba52c3b7f622aaabde5
```

Проверка через Harbor API:
```
lera@lab-k8s:~$ curl 'https://harbor.k8s.labs.itmo.loc/api/v2.0/projects/public-helm/repositories' -u 'admin:Harbor12345'
[
    {
        "artifact_count": 1,
        "creation_time": "2025-11-26T12:49:02.715Z",
        "id": 3,
        "name": "public-helm/flask-app",
        "project_id": 3,
        "pull_count": 0,
        "update_time": "2025-11-26T12:49:02.715Z"
    }
]
```

Установка приложения через Helm из Harbor OCI registry:
```
lera@lab-k8s:~$ helm install flask-app oci://harbor.k8s.labs.itmo.loc/public-helm/flask-app --version 1.0.0 -n default
Pulled: harbor.k8s.labs.itmo.loc/public-helm/flask-app:1.0.0
Digest: sha256:5cf804bd2890e334a3a19365cfb386f153b5f2af6b368ba52c3b7f622aaabde5
NAME: flask-app
LAST DEPLOYED: Wed Nov 26 13:51:17 2025
NAMESPACE: default
STATUS: deployed
REVISION: 1
TEST SUITE: None
NOTES:
Норм задеплоили
```

Проверка статуса подов:
```
lera@lab-k8s:~$ microk8s kubectl get pods -l app=flask-app -n default
NAME                         READY   STATUS    RESTARTS   AGE
flask-app-6b7c4f489b-5sw8p   1/1     Running   0          2m
flask-app-6b7c4f489b-68zxr   1/1     Running   0          2m
```

Проверка сервисов и Ingress:
```
lera@lab-k8s:~$ microk8s kubectl get svc,ingress,configmap -l app=flask-app -n default
NAME                TYPE        CLUSTER-IP       EXTERNAL-IP   PORT(S)    AGE
service/flask-app   ClusterIP   10.152.183.190   <none>        5000/TCP   2m

NAME                                  CLASS    HOSTS                     ADDRESS     PORTS     AGE
ingress.networking.k8s.io/flask-app   public   flask.k8s.labs.itmo.loc   127.0.0.1   80, 443   2m

NAME                         DATA   AGE
configmap/flask-app-config   4      2m
```

Проверка переменных окружения:
```
lera@lab-k8s:~$ microk8s kubectl exec flask-app-6b7c4f489b-5sw8p -- env | grep -E '(REDIS|QDRANT)_HOST|_PORT=' | head -4
REDIS_HOST=redis-master.default.svc.cluster.local
REDIS_PORT=6379
QDRANT_HOST=qdrant.default.svc.cluster.local
QDRANT_PORT=6333
```

Проверка списка Helm релизов:
```
lera@lab-k8s:~$ helm list -n default
NAME     	NAMESPACE	REVISION	UPDATED                                	STATUS  	CHART          	APP VERSION
flask-app	default  	1       	2025-11-26 13:51:17.704083938 +0000 UTC	deployed	flask-app-1.0.0	1.0        
harbor   	default  	1       	2025-11-24 17:13:13.750700576 +0000 UTC	deployed	harbor-1.18.0  	2.14.0     
qdrant   	default  	1       	2025-11-24 17:45:04.936468681 +0000 UTC	deployed	qdrant-1.16.0  	v1.16.0    
redis    	default  	1       	2025-11-24 17:38:52.204754074 +0000 UTC	deployed	redis-24.0.0   	8.4.0      
```

Тестирование API через Ingress:
```
lera@lab-k8s:~$ curl -k -H 'Host: flask.k8s.labs.itmo.loc' https://192.168.1.72/
{
    "endpoints": {
        "/": "Home page",
        "/cache/get/<key>": "GET - Get cache value",
        "/cache/set": "POST - Set cache value",
        "/cache/stats": "GET - Redis cache statistics",
        "/health": "Health check",
        "/vector/add": "POST - Add document vector",
        "/vector/count": "GET - Get documents count",
        "/vector/search": "POST - Search similar vectors"
    },
    "message": "Flask App with Redis and Qdrant",
    "status": "running"
}
```

Проверка health check:
```
lera@lab-k8s:~$ curl -k -H 'Host: flask.k8s.labs.itmo.loc' https://192.168.1.72/health
{
    "overall": "ok",
    "qdrant": "ok",
    "redis": "ok"
}
```

Тестирование Redis интеграции:
```
lera@lab-k8s:~$ curl -k -X POST -H 'Host: flask.k8s.labs.itmo.loc' -H 'Content-Type: application/json' \
  https://192.168.1.72/cache/set -d '{"key": "test", "value": "hello from helm"}'
{
    "key": "test",
    "status": "success",
    "ttl": null
}

lera@lab-k8s:~$ curl -k -H 'Host: flask.k8s.labs.itmo.loc' https://192.168.1.72/cache/get/test
{
    "key": "test",
    "status": "hit",
    "ttl": -1,
    "value": "hello from helm"
}
```
