# 婚庆策划执行平台

策划师、新人、供应商三方协作完成婚礼方案的提案设计、预算审核、流程编排和现场执行调度，确保每个环节按时落地。

界面使用 Vue 3 + Vite + TypeScript，服务使用 FastAPI（Python）。
两边各自独立启动，前端 dev server 已关掉自动打开页面，启动后按终端打印的地址手工打开。

## 目录结构

```text
.
├── frontend/                 Vue 3 + Vite + TypeScript 前端
│   ├── src/views/WorkbenchView.vue|tsx  全部模块共享工作台
│   ├── src/data/modules.ts              18个业务模块配置
│   ├── src/api/              统一请求封装
│   └── vite.config.ts        dev server 配置（open: false）
├── backend/                  FastAPI（Python） 后端
│   ├── app/routers/resource.py  通用查询/导出/登记/动作接口
│   ├── app/routers/opening.py   开场准备凭据专用办理接口
│   ├── app/services/<key>.py    每个模块独立领域逻辑
│   ├── app/services/opening_readiness.py  缺勤开场/候补补签领域逻辑
│   ├── app/services/base.py     共享服务骨架
│   ├── app/store.py          内存数据仓库与示例数据
│   └── tests/                开场准备凭据领域规则测试
├── .gitignore
└── docker-compose.yml
```

## 启动

### 后端

```bash
cd backend
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
./run.sh
```

健康检查：`curl http://127.0.0.1:8000/api/health`

### 前端

```bash
cd frontend
npm ci
npm run dev
```

前端默认监听 `http://127.0.0.1:5173/`，dev server 不会自动打开浏览器，
需要自己访问。`/api` 由 vite 代理到后端 `http://127.0.0.1:8000`。

## 业务模块

| 模块 | 目录 | 业务对象 | 主要字段 |
| --- | --- | --- | --- |
| 婚礼方案 | `proposal` | 方案书 | 婚礼主题、场地类型、宾客规模 |
| 场地面审 | `venue` | 场地记录 | 场地名称、可用档期、容纳人数 |
| 供应商报价 | `vendor_quote` | 报价单 | 供应商名称、服务品类、单价明细 |
| 流程彩排 | `runway` | 彩排记录 | 彩排日期、参与人员、环节时长 |
| 费用管控 | `cost_control` | 支出记录 | 费用项目、预算额度、实际支出 |
| 宾客名册 | `guest_list` | 宾客信息 | 宾客姓名、关系分类、席位安排 |
| 仪式流程 | `ceremony_flow` | 流程环节 | 环节名称、预定时间、负责人选 |
| 餐饮桌次 | `catering` | 宴席方案 | 菜单套餐、桌数安排、忌口清单 |
| 布置工程 | `decoration` | 布置方案 | 设计效果、材料清单、搭建日期 |
| 礼服试穿 | `dress_fitting` | 试穿记录 | 礼服款式、尺码修改、试穿日期 |
| 妆发造型 | `makeup` | 造型方案 | 化妆师、发型设计、试妆日期 |
| 摄影录像 | `photo_video` | 拍摄计划 | 摄影师、拍摄清单、取景地点 |
| 演出节目 | `entertainment` | 节目单 | 节目类型、表演时长、演员名单 |
| 婚车调度 | `transport` | 车辆安排 | 车辆型号、司机安排、接送路线 |
| 应急预案 | `emergency` | 应急方案 | 风险场景、备选方案、联系人 |
| 排期统筹 | `rehearsal_schedule` | 时间节点 | 任务名称、开始时间、截止时间 |
| 合同管理 | `contract` | 服务合同 | 签约方、服务内容、合同金额 |
| 善后收尾 | `post_wedding` | 收尾记录 | 归还事项、结算金额、完成日期 |
| 人员资质授权 | `qualification` | 资质授权 | 人员姓名、资质编号、授权环节、有效期至 |
| 开场准备凭据 | `opening_readiness` | 开场凭据（专用接口） | 场次名称、入场位、关联环节、关联造型、总控 |

## 妆发缺勤的无接替人员开场办理

妆发造型临时缺勤且无人能补位时，妆发与仪式流程通过**开场准备凭据**交接，
入口是前端「开场准备凭据」页和 `/api/opening-readiness/*` 接口。

办理链路与约束：

1. 登记凭据，关联一场仪式流程环节和一个妆发造型方案；凭据内置
   底妆、发型（妆发）与复杂头饰佩戴（佩饰，需实际能力授权）三类步骤。
2. 主造型师报缺勤后，需资质的佩饰步骤立即转为「不得启动」：
   无合格补位时不能把它写成原步骤已完成，原版带头饰入场进入不得启动清单。
3. 总控可同时批准「不用头饰的简版入场」和「原版带头饰入场」；
   凭据快照始终区分**已经完成的妆发、被批准改用的简版、仍不得启动的仪式段**。
4. 开场办理做安全核验：佩饰未经合格人员确认时原版开场驳回，
   妆发齐全时简版可开场；同一次缺勤只允许一条生效中的开场/改排提示，
   同一入场位全局只能实际开场一次；改排/换回原造型仅限尚未开始的环节。
5. 实际开场或改排请求会回写到仪式流程记录（`开场凭据`、`现场状态`、
   `开场请求记录`），并可用 `GET /api/opening-readiness/ceremony-links/{环节id}` 查询。
6. 佩饰准备无效期间，妆发人员仍可通过
   `GET /api/opening-readiness/credentials/{id}/recoverable` 核对可补办步骤。
7. 候补到场后补签：凭「人员资质授权」模块里状态为已确认的授权核验资质，
   返回本轮实际发的是简版还是原版、候补能否接手该入场位；
   合格候补可解除佩饰的不得启动并完成确认。

后端测试：`cd backend && .venv/bin/python -m unittest tests.test_opening_readiness -v`

## 约定

- 全部模块共享`frontend/src/views/WorkbenchView.vue|tsx`和一套资源路由。
- 各模块的校验和状态流转位于对应的服务文件中。
- 列表接口统一返回 `{ items, total, page, size }`，动作接口统一返回 `{ ok, message }`。
- 状态流转只允许在 `app/services` 里改，路由层不做业务判断。
