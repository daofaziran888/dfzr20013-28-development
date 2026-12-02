"""业务路由汇总：开场准备凭据专用路由先注册，通用资源路由兜底。"""
from __future__ import annotations

from app.routers import opening, resource

ROUTERS = [opening, resource]
