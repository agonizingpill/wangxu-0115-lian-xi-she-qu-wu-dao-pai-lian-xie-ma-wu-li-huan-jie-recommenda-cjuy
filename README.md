# 联席 · 社区舞蹈排练鞋码物理换借推荐

河湾社区舞团在红排练室和附室存鞋。旧借用簿只有尺码，左右脚差、地板适用鞋底、鞋托迁移和实物已借通常各记一处。本服务先按同团同室和实体尺规筛选，再用已同意的试穿反馈排序，保留借出、实物回位和重检。样例为虚构参与者和物资。

| 身份 | 工作 |
|---|---|
| admin | 设排练和鞋托、管序号、独立签取出 |
| operator | 记脚尺与实测、提候选、场内试穿和反馈、办理返还 |
| viewer | 查排练、库存及签借串联 |

1. 舞者柳湾在 MARLEY-EVE 同团排练开始前登记左右尺 241、242 mm。
2. 以当前红厅地板和可达鞋托排序，PAIR-RIVER 为首。
3. 同一双鞋后来移入附室，先前试穿不能继续训练，也不能在红厅签。
4. 重算后选 PAIR-BANK，按左右实物标签实际试穿。
5. 记录确认反馈，允许新的同脚型偏好概率更新。
6. 当班管理员签鞋，排练后收回原标。
7. 即使返还自报清洁，先持留待新实测才能重新上架。

## 运行

```sh
python3 -m app demo
python3 -m unittest discover -s tests -q
python3 -m app seed
python3 -m app call rehearsal-calendar --role viewer --body '{"troupe":"TEAM-WAVE","as_of":29000}'
cp .env.example .env
docker compose up -d --build --wait
```

`POST /session` 传 `role` 和 `password`。演示密码为 `admin-demo`、`operator-demo`、`viewer-demo`。命令路由 `POST /commands/<command>`，可用集由 `python3 -m app commands --role operator` 给出。 `/health` 检查运行。

使用 Python 3.11.2 标准库和 SQLite WAL。 [实物点测](docs/physical-sizing.md) [候选转换](docs/flex-ranking.md) [交借与归还](docs/dance-loan.md)。MIT License。
