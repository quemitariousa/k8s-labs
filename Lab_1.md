## Отчет
### Часть 1. Подготовка виртуальных машин

Созданные ВМ

![](20251123183146.png)

lab-k8s 
![](20251124190257.png)

lab-mlflow
![](20251124190315.png)

Проверка сетевой связности

![](20251123183031.png)
![](20251123183111.png)

### Часть 2. Установка и настройка Kubernetes

microk8s был установлен при установке ubuntu

Работающий microk8s

![](20251123201515.png)

Настройка kubectl
```
lera@lab-k8s:~$ sudo usermod -a -G microk8s lera
lera@lab-k8s:~$ sudo chown -R lera ~/.kube
lera@lab-k8s:~$ microk8s status
microk8s is running
high-availability: no
  datastore master nodes: 127.0.0.1:19001
  datastore standby nodes: none
...
```

Включение плагинов: 
- `microk8s enable ingress`
- `microk8s enable hostpath-storage`

### Часть 3. Развертывание тестового приложения

Deployment файл:
```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: nginx-deployment
  labels:
      app: nginx
spec:
  replicas: 2
  selector:
    matchLabels:
      app:  nginx
  template:
    metadata:
      labels:
        app: nginx
    spec:
      containers:
        - name: nginx
          image: nginx:latest
          ports:
            - containerPort: 80
```

Применение манифеста:
```
lera@lab-k8s:~$ microk8s kubectl apply -f nginx-deployment.yml
deployment.apps/nginx-deployment created
```

Проверка состояния подов:
```
lera@lab-k8s:~$ microk8s kubectl get pods
NAME                              READY   STATUS    RESTARTS   AGE
nginx-deployment-96b9d695-jnbbh   1/1     Running   0          3h51m
nginx-deployment-96b9d695-ntm48   1/1     Running   0          3h51m
```

Service файл:
```yaml
apiVersion: v1
kind: Service
metadata:
  name: nginx-service
spec:
  type: NodePort
  selector:
    app: nginx
  ports:
    - protocol: TCP
      port: 80
      targetPort: 80
      nodePort: 30080
```

Применение манифеста:
```
lera@lab-k8s:~$ microk8s kubectl apply -f nginx-service.yml
service/nginx-service created
```

Проверка состояния сервиса:
```
lera@lab-k8s:~$ microk8s kubectl get services
NAME            TYPE        CLUSTER-IP      EXTERNAL-IP   PORT(S)        AGE
kubernetes      ClusterIP   10.152.183.1    <none>        443/TCP        6h25m
nginx-service   NodePort    10.152.183.98   <none>        80:30080/TCP   3s
```

Тестирование доступности приложения с самого сервера:
```
lera@lab-k8s:~$ curl -I http://localhost:30080
HTTP/1.1 200 OK
Server: nginx/1.29.3
Date: Sun, 23 Nov 2025 21:22:53 GMT
Content-Type: text/html
Content-Length: 615
Last-Modified: Tue, 28 Oct 2025 12:05:10 GMT
Connection: keep-alive
ETag: "6900b176-267"
Accept-Ranges: bytes
```

Тестирование доступности приложения извне:
```
$ curl -I http://192.168.1.72:30080
HTTP/1.1 200 OK
Server: nginx/1.29.3
Date: Sun, 23 Nov 2025 21:22:57 GMT
Content-Type: text/html
Content-Length: 615
Last-Modified: Tue, 28 Oct 2025 12:05:10 GMT
Connection: keep-alive
ETag: "6900b176-267"
Accept-Ranges: bytes
```

Просмотр подов с расширенной информацией:
```
lera@lab-k8s:~$ microk8s kubectl get pods -o wide
NAME                              READY   STATUS    RESTARTS   AGE     IP            NODE      NOMINATED NODE   READINESS GATES
nginx-deployment-96b9d695-jnbbh   1/1     Running   0          3h56m   10.1.18.134   lab-k8s   <none>           <none>
nginx-deployment-96b9d695-ntm48   1/1     Running   0          3h56m   10.1.18.133   lab-k8s   <none>           <none>
```

Просмотр логов пода:
```
lera@lab-k8s:~$ microk8s kubectl logs nginx-deployment-96b9d695-jnbbh --tail=20
/docker-entrypoint.sh: /docker-entrypoint.d/ is not empty, will attempt to perform configuration
/docker-entrypoint.sh: Looking for shell scripts in /docker-entrypoint.d/
/docker-entrypoint.sh: Launching /docker-entrypoint.d/10-listen-on-ipv6-by-default.sh
10-listen-on-ipv6-by-default.sh: info: Getting the checksum of /etc/nginx/conf.d/default.conf
10-listen-on-ipv6-by-default.sh: info: Enabled listen on IPv6 in /etc/nginx/conf.d/default.conf
/docker-entrypoint.sh: Sourcing /docker-entrypoint.d/15-local-resolvers.envsh
/docker-entrypoint.sh: Launching /docker-entrypoint.d/20-envsubst-on-templates.sh
/docker-entrypoint.sh: Launching /docker-entrypoint.d/30-tune-worker-processes.sh
/docker-entrypoint.sh: Configuration complete; ready for start up
2025/11/23 17:27:09 [notice] 1#1: using the "epoll" event method
2025/11/23 17:27:09 [notice] 1#1: nginx/1.29.3
...
```

Описание пода:
```
lera@lab-k8s:~$ microk8s kubectl describe pod nginx-deployment-96b9d695-jnbbh
Name:             nginx-deployment-96b9d695-jnbbh
Namespace:        default
Priority:         0
Service Account:  default
Node:             lab-k8s/192.168.1.72
Start Time:       Sun, 23 Nov 2025 17:27:02 +0000
Labels:           app=nginx
                  pod-template-hash=96b9d695
...
```

### Часть 4. Развертывание и настройка внутреннего DNS-сервера

Установка bind9:
```
lera@lab-k8s:~$ sudo apt install -y bind9 bind9utils
```

Конфигурация `/etc/bind/named.conf.options`:
```
options {
	directory "/var/cache/bind";

	// Forwarders to public DNS servers
	forwarders {
		1.1.1.1;
		8.8.8.8;
	};

	// Forward queries only if we cannot resolve them locally
	forward first;

	// Allow queries from any source
	allow-query { any; };

	// Enable DNS recursion
	recursion yes;

	// Listen on all interfaces
	listen-on { any; };
	listen-on-v6 { any; };
};
```

Проверка синтаксиса конфигурации:
```
lera@lab-k8s:~$ sudo named-checkconf
```

Перезапуск службы:
```
lera@lab-k8s:~$ sudo systemctl restart named
```

Проверка статуса службы:
```
lera@lab-k8s:~$ sudo systemctl status named
● named.service - BIND Domain Name Server
     Loaded: loaded (/usr/lib/systemd/system/named.service; enabled; preset: enabled)
     Active: active (running) since Sun 2025-11-23 22:07:09 UTC; 4s ago
       Docs: man:named(8)
   Main PID: 655561 (named)
     Status: "running"
      Tasks: 10 (limit: 6208)
     Memory: 6.6M (peak: 7.1M)
        CPU: 17ms
     CGroup: /system.slice/named.service
             └─655561 /usr/sbin/named -f -u bind

Nov 23 22:07:09 lab-k8s named[655561]: managed-keys-zone: loaded serial 2
Nov 23 22:07:09 lab-k8s named[655561]: all zones loaded
Nov 23 22:07:09 lab-k8s named[655561]: FIPS mode is disabled
Nov 23 22:07:09 lab-k8s named[655561]: running
Nov 23 22:07:09 lab-k8s systemd[1]: Started named.service - BIND Domain Name Server.
```

Тестирование работы DNS-сервера:
```
lera@lab-k8s:~$ dig @localhost google.com +short
142.251.1.102
142.251.1.113
142.251.1.100
142.251.1.139
142.251.1.138
142.251.1.101
```

Настройка DNS зоны labs.itmo.loc:

Добавление зоны в `/etc/bind/named.conf.local`:
```
zone "labs.itmo.loc" {
    type master;
    file "/etc/bind/zones/db.labs.itmo.loc";
};
```

Создание директории для файлов зон:
```
lera@lab-k8s:~$ sudo mkdir -p /etc/bind/zones
```

Создание файла зоны `/etc/bind/zones/db.labs.itmo.loc`:
```
$TTL    604800
@       IN      SOA     ns1.labs.itmo.loc. admin.labs.itmo.loc. (
                              2         ; Serial
                         604800         ; Refresh
                          86400         ; Retry
                        2419200         ; Expire
                         604800 )       ; Negative Cache TTL
;
; Name servers
@       IN      NS      ns1.labs.itmo.loc.

; A records
ns1             IN      A       192.168.1.72
mlflow          IN      A       192.168.1.152

; Wildcard for k8s subdomain
*.k8s           IN      A       192.168.1.72
```

Установка прав доступа:
```
lera@lab-k8s:~$ sudo chown bind:bind /etc/bind/zones/db.labs.itmo.loc
lera@lab-k8s:~$ sudo chmod 644 /etc/bind/zones/db.labs.itmo.loc
```

Проверка синтаксиса файла зоны:
```
lera@lab-k8s:~$ sudo named-checkzone labs.itmo.loc /etc/bind/zones/db.labs.itmo.loc
zone labs.itmo.loc/IN: loaded serial 2
OK
```

Проверка конфигурации и перезапуск:
```
lera@lab-k8s:~$ sudo named-checkconf
lera@lab-k8s:~$ sudo systemctl restart named
lera@lab-k8s:~$ sudo systemctl status named
● named.service - BIND Domain Name Server
     Loaded: loaded (/usr/lib/systemd/system/named.service; enabled; preset: enabled)
     Active: active (running) since Sun 2025-11-23 22:12:11 UTC; 546ms ago
       Docs: man:named(8)
   Main PID: 663809 (named)
     Status: "running"
```

Тестирование DNS зоны:
```
lera@lab-k8s:~$ dig @localhost mlflow.labs.itmo.loc +short
192.168.1.152

lera@lab-k8s:~$ dig @localhost test.k8s.labs.itmo.loc +short
192.168.1.72

lera@lab-k8s:~$ dig @localhost app.k8s.labs.itmo.loc +short
192.168.1.72
```

Настройка ВМ №2 для использования DNS-сервера на ВМ №1:

Просмотр текущей конфигурации DNS:
```
lera@vm2:~$ resolvectl status
Global
         Protocols: -LLMNR -mDNS -DNSOverTLS DNSSEC=no/unsupported
  resolv.conf mode: stub

Link 2 (ens18)
    Current Scopes: DNS
         Protocols: +DefaultRoute -LLMNR -mDNS -DNSOverTLS DNSSEC=no/unsupported
Current DNS Server: 192.168.1.1
       DNS Servers: 192.168.1.1
     Default Route: yes
```

Обновление конфигурации netplan `/etc/netplan/00-installer-config.yaml`:
```yaml
# This is the network config written by 'subiquity'
network:
  ethernets:
    ens18:
      dhcp4: true
      dhcp6: true
      match:
        macaddress: bc:24:11:f8:85:95
      set-name: ens18
      nameservers:
        addresses: [192.168.1.72, 1.1.1.1]
  version: 2
```

Применение конфигурации:
```
lera@vm2:~$ sudo netplan apply
```

Проверка обновленной конфигурации:
```
lera@vm2:~$ resolvectl status
Global
         Protocols: -LLMNR -mDNS -DNSOverTLS DNSSEC=no/unsupported
  resolv.conf mode: stub

Link 2 (ens18)
    Current Scopes: DNS
         Protocols: +DefaultRoute -LLMNR -mDNS -DNSOverTLS DNSSEC=no/unsupported
       DNS Servers: 192.168.1.72
     Default Route: yes
```

Тестирование разрешения имен на ВМ №2:
```
lera@vm2:~$ dig mlflow.labs.itmo.loc +short
192.168.1.152

lera@vm2:~$ dig test.k8s.labs.itmo.loc +short
192.168.1.72

lera@vm2:~$ dig google.com +short
173.194.221.139
173.194.221.102
173.194.221.113
173.194.221.100
173.194.221.101
173.194.221.138
```

Добавление DNS сервера на локальное устройство: `echo 192.168.1.72 > /etc/resolv.conf`

Проверка:
```
~ > dig mlflow.labs.itmo.loc +short
192.168.1.152
```

### Часть 5. Настройка CoreDNS в Kubernetes

Просмотр текущей конфигурации CoreDNS:
```
lera@lab-k8s:~$ microk8s kubectl get configmap coredns -n kube-system -o yaml
apiVersion: v1
data:
  Corefile: |
    .:53 {
        errors
        health {
          lameduck 5s
        }
        ready
        log . {
          class error
        }
        kubernetes cluster.local in-addr.arpa ip6.arpa {
          pods insecure
          fallthrough in-addr.arpa ip6.arpa
        }
        prometheus :9153
        forward . /etc/resolv.conf
        cache 30
        loop
        reload
        loadbalance
    }
...
```

Создание обновленного ConfigMap (`coredns-configmap.yaml`) с добавлением зоны labs.itmo.loc:
```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: coredns
  namespace: kube-system
  labels:
    addonmanager.kubernetes.io/mode: EnsureExists
    k8s-app: kube-dns
data:
  Corefile: |
    labs.itmo.loc:53 {
        errors
        cache 30
        forward . 192.168.1.72
        log
    }
    .:53 {
        errors
        health {
          lameduck 5s
        }
        ready
        log . {
          class error
        }
        kubernetes cluster.local in-addr.arpa ip6.arpa {
          pods insecure
          fallthrough in-addr.arpa ip6.arpa
        }
        prometheus :9153
        forward . /etc/resolv.conf
        cache 30
        loop
        reload
        loadbalance
    }
```

Применение обновленной конфигурации:
```
lera@lab-k8s:~$ microk8s kubectl apply -f coredns-configmap.yaml
configmap/coredns configured
```

Перезапуск пода CoreDNS:
```
lera@lab-k8s:~$ microk8s kubectl get pods -n kube-system -l k8s-app=kube-dns
NAME                       READY   STATUS    RESTARTS   AGE
coredns-79b94494c7-nf9nf   1/1     Running   0          7h39m

lera@lab-k8s:~$ microk8s kubectl delete pod -n kube-system coredns-79b94494c7-nf9nf
pod "coredns-79b94494c7-nf9nf" deleted

lera@lab-k8s:~$ microk8s kubectl get pods -n kube-system -l k8s-app=kube-dns
NAME                       READY   STATUS    RESTARTS   AGE
coredns-79b94494c7-lxc29   1/1     Running   0          16s
```

Тестирование DNS разрешения внутри подов:
```
lera@lab-k8s:~$ microk8s kubectl run test-dns --image=busybox:1.28 --restart=Never --rm -it -- nslookup mlflow.labs.itmo.loc
Server:    10.152.183.10
Address 1: 10.152.183.10 kube-dns.kube-system.svc.cluster.local

Name:      mlflow.labs.itmo.loc
Address 1: 192.168.1.152 lab-mlflow
pod "test-dns" deleted
```

### Часть 5. Выпуск самоподписанных сертификатов

Создание директории для CA:
```
lera@lab-k8s:~$ mkdir -p ~/ca
```

Генерация приватного ключа для корневого CA:
```
lera@lab-k8s:~/ca$ openssl genrsa -out ca-key.pem 4096
```

Создание самоподписанного корневого сертификата CA:
```
lera@lab-k8s:~/ca$ openssl req -new -x509 -days 3650 -key ca-key.pem -sha256 -out ca-cert.pem \
    -subj '/C=RU/ST=Saint-Petersburg/L=Saint-Petersburg/O=ITMO Labs/OU=IT Department/CN=ITMO Labs Root CA'
```

Проверка созданного сертификата:
```
lera@lab-k8s:~/ca$ openssl x509 -in ca-cert.pem -noout -subject -issuer -dates
subject=C=RU, ST=Saint-Petersburg, L=Saint-Petersburg, O=ITMO Labs, OU=IT Department, CN=ITMO Labs Root CA
issuer=C=RU, ST=Saint-Petersburg, L=Saint-Petersburg, O=ITMO Labs, OU=IT Department, CN=ITMO Labs Root CA
notBefore=Nov 23 22:52:55 2025 GMT
notAfter=Nov 21 22:52:55 2035 GMT
```

Выпуск wildcard-сертификата для доменов:

Генерация приватного ключа для сервера:
```
lera@lab-k8s:~/ca$ openssl genrsa -out server-key.pem 4096
```

Создание конфигурационного файла для CSR (`server-csr.cnf`):
```ini
[req]
default_bits = 4096
prompt = no
default_md = sha256
distinguished_name = dn
req_extensions = v3_req

[dn]
C = RU
ST = Saint-Petersburg
L = Saint-Petersburg
O = ITMO Labs
OU = IT Department
CN = *.k8s.labs.itmo.loc

[v3_req]
subjectAltName = @alt_names

[alt_names]
DNS.1 = *.k8s.labs.itmo.loc
DNS.2 = k8s.labs.itmo.loc
DNS.3 = *.mlflow.labs.itmo.loc
DNS.4 = mlflow.labs.itmo.loc
```

Создание конфигурационного файла расширений (`server-ext.cnf`):
```ini
subjectAltName = @alt_names
extendedKeyUsage = serverAuth

[alt_names]
DNS.1 = *.k8s.labs.itmo.loc
DNS.2 = k8s.labs.itmo.loc
DNS.3 = *.mlflow.labs.itmo.loc
DNS.4 = mlflow.labs.itmo.loc
```

Создание запроса на сертификат (CSR):
```
lera@lab-k8s:~/ca$ openssl req -new -key server-key.pem -out server.csr -config server-csr.cnf
```

Подписание CSR с помощью CA:
```
lera@lab-k8s:~/ca$ openssl x509 -req -in server.csr -CA ca-cert.pem -CAkey ca-key.pem \
    -CAcreateserial -out server-cert.pem -days 365 -sha256 -extfile server-ext.cnf
Certificate request self-signature ok
subject=C=RU, ST=Saint-Petersburg, L=Saint-Petersburg, O=ITMO Labs, OU=IT Department, CN=*.k8s.labs.itmo.loc
```

Проверка выпущенного сертификата:
```
lera@lab-k8s:~/ca$ openssl x509 -in server-cert.pem -noout -subject -issuer -dates
subject=C=RU, ST=Saint-Petersburg, L=Saint-Petersburg, O=ITMO Labs, OU=IT Department, CN=*.k8s.labs.itmo.loc
issuer=C=RU, ST=Saint-Petersburg, L=Saint-Petersburg, O=ITMO Labs, OU=IT Department, CN=ITMO Labs Root CA
notBefore=Nov 24 09:22:35 2025 GMT
notAfter=Nov 24 09:22:35 2026 GMT
```

Добавление корневого сертификата CA в доверенные на ВМ №1:
```
lera@lab-k8s:~$ sudo cp ~/ca/ca-cert.pem /usr/local/share/ca-certificates/itmo-labs-ca.crt
lera@lab-k8s:~$ sudo update-ca-certificates
Updating certificates in /etc/ssl/certs...
1 added, 0 removed; done.
Running hooks in /etc/ca-certificates/update.d...
done.
```

Добавление корневого сертификата CA в доверенные на ВМ №2:
```
lera@vm2:~$ sudo cp ~/ca-cert.pem /usr/local/share/ca-certificates/itmo-labs-ca.crt
lera@vm2:~$ sudo update-ca-certificates
Updating certificates in /etc/ssl/certs...
1 added, 0 removed; done.
Running hooks in /etc/ca-certificates/update.d...
done.
```

Добавление корневого сертификата CA в доверенные на локальной машине:
```
sudo cp ca-cert.pem /etc/ca-certificates/trust-source/anchors/labs-cert.pem
sudo trust extract-compat
```

Перезапуск containerd для microk8s:
```
lera@lab-k8s:~$ sudo systemctl restart snap.microk8s.daemon-containerd.service
lera@lab-k8s:~$ sudo systemctl status snap.microk8s.daemon-containerd.service
● snap.microk8s.daemon-containerd.service - Service for snap application microk8s.daemon-containerd
     Loaded: loaded (/etc/systemd/system/snap.microk8s.daemon-containerd.service; enabled; preset: enabled)
     Active: active (running) since Mon 2025-11-24 09:26:49 UTC; 5s ago
   Main PID: 1680628 (containerd)
```

Проверка верификации сертификата:
```
lera@lab-k8s:~$ openssl verify ~/ca/server-cert.pem
/home/lera/ca/server-cert.pem: OK

lera@vm2:~$ openssl verify ~/server-cert.pem
/home/lera/server-cert.pem: OK
```

Создание Secret с TLS сертификатом:
```
lera@lab-k8s:~$ microk8s kubectl create secret tls labs-tls-secret --cert=server-cert.pem --key=server-key.pem
secret/labs-tls-secret created
```

Создание манифеста Ingress (`nginx-ingress.yaml`):
```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: nginx-ingress
  annotations:
    nginx.ingress.kubernetes.io/ssl-redirect: "true"
spec:
  tls:
  - hosts:
    - test.k8s.labs.itmo.loc
    secretName: labs-tls-secret
  rules:
  - host: test.k8s.labs.itmo.loc
    http:
      paths:
      - path: /
        pathType: Prefix
        backend:
          service:
            name: nginx-service
            port:
              number: 80
```

Применение манифеста:
```
lera@lab-k8s:~$ microk8s kubectl apply -f nginx-ingress.yaml
ingress.networking.k8s.io/nginx-ingress created
```

Проверка статуса Ingress:
```
lera@lab-k8s:~$ microk8s kubectl get ingress
NAME            CLASS    HOSTS                    ADDRESS     PORTS     AGE
nginx-ingress   public   test.k8s.labs.itmo.loc   127.0.0.1   80, 443   5s

lera@lab-k8s:~$ microk8s kubectl describe ingress nginx-ingress
Name:             nginx-ingress
Labels:           <none>
Namespace:        default
Address:          127.0.0.1
Ingress Class:    public
Default backend:  <default>
TLS:
  labs-tls-secret terminates test.k8s.labs.itmo.loc
Rules:
  Host                    Path  Backends
  ----                    ----  --------
  test.k8s.labs.itmo.loc  
                          /   nginx-service:80 (10.1.18.133:80,10.1.18.134:80)
Annotations:              nginx.ingress.kubernetes.io/ssl-redirect: true
Events:
  Type    Reason  Age               From                      Message
  ----    ------  ----              ----                      -------
  Normal  Sync    8s (x2 over 11s)  nginx-ingress-controller  Scheduled for sync
```

Проверка сертификата:
```
lera@lab-k8s:~$ openssl s_client -connect 192.168.1.72:443 -servername test.k8s.labs.itmo.loc < /dev/null 2>/dev/null | openssl x509 -noout -subject -issuer -dates
subject=C=RU, ST=Saint-Petersburg, L=Saint-Petersburg, O=ITMO Labs, OU=IT Department, CN=*.k8s.labs.itmo.loc
issuer=C=RU, ST=Saint-Petersburg, L=Saint-Petersburg, O=ITMO Labs, OU=IT Department, CN=ITMO Labs Root CA
notBefore=Nov 24 09:22:35 2025 GMT
notAfter=Nov 24 09:22:35 2026 GMT
```

Проверка из браузера

![](20251124165623.png)

![](20251124165652.png)