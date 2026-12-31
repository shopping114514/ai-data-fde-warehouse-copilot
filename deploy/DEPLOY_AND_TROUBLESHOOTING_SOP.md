# FDE 现场部署与故障排查 SOP（Linux / Docker / Kubernetes）

## 1. 一键本地与容器部署

### 1.1 Docker Compose 交付启动
```bash
cd deploy
docker compose up -d --build
# 健康与对账检查
curl -s http://127.0.0.1:8001/api/health
```

### 1.2 Kubernetes 清单部署
```bash
kubectl apply -f deploy/k8s/configmap.yaml
kubectl apply -f deploy/k8s/deployment.yaml
kubectl apply -f deploy/k8s/service.yaml
kubectl rollout status deployment/fde-warehouse-copilot
```

---

## 2. Linux 现场排查常用命令清单

| 故障现象 | 排查命令 | 判断要点 |
| :--- | :--- | :--- |
| 端口冲突 / 服务起不来 | `ss -tulpn \| grep 8000` 或 `lsof -i :8000` | 确认是否被旧 uvicorn/nginx 进程占用 |
| 进程异常退出 / OOM | `dmesg -T \| grep -i oom`、`free -h`、`df -h` | 检查内存打满或磁盘满导致 DuckDB 写盘失败 |
| 容器启动失败 / 反复重启 | `docker ps -a`、`docker logs --tail 100 fde-warehouse-copilot` | 查看 Python 依赖缺失或 ETL 对账报错栈 |
| K8s Pod 卡在 CrashLoopBackOff | `kubectl get pods -l app=fde-warehouse-copilot`<br>`kubectl describe pod <pod-name>`<br>`kubectl logs <pod-name> --previous` | 检查 `ImagePullBackOff`、探针超时或 ConfigMap 缺失 |
| 在线排查容器内数据对账 | `kubectl exec -it <pod-name> -- python warehouse/etl_pipeline.py` | 重跑幂等 ETL 并即时查看 ODS/DWD/Quarantine 守恒结果 |

---

## 3. 典型交付异常处理手册

1. **对账告警（`all_passed: false`）**：先查 `dwd_order_quarantine` 按 `reject_reason` 聚合分布，区分是上游重复推单还是新增未登记状态码；严禁手动修改 ADS 结果表凑平。
2. **业务反馈“问数返回 403”**：核对请求头 `X-Role` 或登录角色是否属于 `EAST_MGR` / `SOUTH_MGR` 尝试跨区查数，属 `sql_guard.py` 正常行级权限拦截。
3. **客户内网无公网访问 LLM**：清空 `OPENAI_API_KEY` 即可自动切换离线确定性本体问数模式，核心看板与高频指标查询不受断网影响。
