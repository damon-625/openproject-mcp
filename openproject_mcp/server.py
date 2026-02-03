#!/usr/bin/env python3
'''OpenProject MCP Server - 亚米 OpenProject 项目管理系统集成'''

import os
import json
from typing import Optional, List
from enum import Enum
import httpx
from pydantic import BaseModel, Field, ConfigDict
from mcp.server.fastmcp import FastMCP
from dotenv import load_dotenv

load_dotenv()

mcp = FastMCP("openproject_mcp")

# 配置
BASE_URL = os.getenv("OPENPROJECT_BASE_URL", "").rstrip("/")
API_KEY = os.getenv("OPENPROJECT_API_KEY", "")


class ResponseFormat(str, Enum):
    MARKDOWN = "markdown"
    JSON = "json"


# Pydantic 输入模型
class ListProjectsInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    response_format: ResponseFormat = Field(default=ResponseFormat.MARKDOWN, description="输出格式")


class GetProjectInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    project_id: str = Field(..., description="项目 ID 或标识符", min_length=1)
    response_format: ResponseFormat = Field(default=ResponseFormat.MARKDOWN, description="输出格式")


class ListWorkPackagesInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    project_id: Optional[str] = Field(default=None, description="项目 ID（可选，不填则列出所有）")
    assignee: Optional[str] = Field(default=None, description="指派人 ID 筛选")
    status: Optional[str] = Field(default=None, description="状态筛选")
    limit: int = Field(default=20, description="返回数量", ge=1, le=100)
    offset: int = Field(default=0, description="偏移量", ge=0)
    response_format: ResponseFormat = Field(default=ResponseFormat.MARKDOWN, description="输出格式")


class GetWorkPackageInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    work_package_id: int = Field(..., description="工作包 ID", ge=1)
    response_format: ResponseFormat = Field(default=ResponseFormat.MARKDOWN, description="输出格式")


class CustomFieldValue(BaseModel):
    '''自定义字段值'''
    model_config = ConfigDict(str_strip_whitespace=True)
    field_id: int = Field(..., description="自定义字段 ID，如 customField1 中的 1")
    value: str = Field(..., description="值：用户ID(如'33')或选项ID(如'603')，多选用逗号分隔")
    is_array: bool = Field(default=False, description="是否为多选字段")


class CreateWorkPackageInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    project_id: str = Field(..., description="项目 ID 或标识符（tech-team 项目用 '3' 或 'tech-team'）", min_length=1)
    subject: str = Field(..., description="工作包标题", min_length=1, max_length=255)
    type_id: int = Field(default=8, description="类型 ID（8=Project, 1=Task, 7=Bug 等）", ge=1)
    description: Optional[str] = Field(default=None, description="描述（支持 Markdown）")
    assignee_id: Optional[int] = Field(default=None, description="指派人用户 ID")
    responsible_id: Optional[int] = Field(default=None, description="负责人用户 ID")
    start_date: Optional[str] = Field(default=None, description="开始日期 (YYYY-MM-DD)")
    due_date: Optional[str] = Field(default=None, description="截止日期 (YYYY-MM-DD)")
    priority_id: int = Field(default=8, description="优先级 ID（8=Normal）")
    status_id: Optional[int] = Field(default=None, description="状态 ID")
    custom_fields: Optional[List[CustomFieldValue]] = Field(default=None, description="自定义字段列表")
    response_format: ResponseFormat = Field(default=ResponseFormat.MARKDOWN, description="输出格式")


class GetSchemaInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    project_id: int = Field(..., description="项目数字 ID（如 3）", ge=1)
    type_id: int = Field(..., description="工作包类型 ID（如 8=Project, 1=Task）", ge=1)



# API 请求工具函数
async def _api_request(endpoint: str, method: str = "GET", json_data: dict = None) -> dict:
    headers = {"Content-Type": "application/json"}
    auth = httpx.BasicAuth("apikey", API_KEY)
    
    async with httpx.AsyncClient() as client:
        response = await client.request(
            method,
            f"{BASE_URL}/api/v3/{endpoint}",
            headers=headers,
            auth=auth,
            json=json_data,
            timeout=30.0
        )
        response.raise_for_status()
        return response.json()


def _handle_error(e: Exception) -> str:
    if isinstance(e, httpx.HTTPStatusError):
        status = e.response.status_code
        if status == 404:
            return "错误: 资源不存在"
        elif status == 403:
            return "错误: 无权限访问"
        elif status == 422:
            detail = e.response.json() if e.response.content else {}
            return f"错误: 验证失败 - {json.dumps(detail, ensure_ascii=False)}"
        return f"错误: API 请求失败 ({status})"
    elif isinstance(e, httpx.TimeoutException):
        return "错误: 请求超时"
    return f"错误: {type(e).__name__} - {str(e)}"


# 工具实现
@mcp.tool(name="openproject_list_projects", annotations={"readOnlyHint": True, "idempotentHint": True})
async def list_projects(params: ListProjectsInput) -> str:
    '''列出所有可访问的 OpenProject 项目'''
    try:
        data = await _api_request("projects")
    except Exception as e:
        return _handle_error(e)
    projects = data.get("_embedded", {}).get("elements", [])
    
    if not projects:
        return "没有找到项目"
    
    if params.response_format == ResponseFormat.JSON:
        return json.dumps([{"id": p["id"], "identifier": p["identifier"], "name": p["name"]} for p in projects], ensure_ascii=False, indent=2)
    
    lines = ["# 项目列表", ""]
    for p in projects:
        lines.append(f"- **{p['name']}** (ID: {p['id']}, 标识: {p['identifier']})")
    return "\n".join(lines)


@mcp.tool(name="openproject_get_project", annotations={"readOnlyHint": True, "idempotentHint": True})
async def get_project(params: GetProjectInput) -> str:
    '''获取项目详情'''
    try:
        data = await _api_request(f"projects/{params.project_id}")
    except Exception as e:
        return _handle_error(e)
    
    if params.response_format == ResponseFormat.JSON:
        return json.dumps(data, ensure_ascii=False, indent=2)
    
    lines = [
        f"# {data['name']}",
        f"- **ID**: {data['id']}",
        f"- **标识**: {data['identifier']}",
        f"- **状态**: {data.get('status', 'N/A')}",
    ]
    if data.get("description", {}).get("raw"):
        lines.append(f"- **描述**: {data['description']['raw']}")
    return "\n".join(lines)


@mcp.tool(name="openproject_list_work_packages", annotations={"readOnlyHint": True, "idempotentHint": True})
async def list_work_packages(params: ListWorkPackagesInput) -> str:
    '''列出工作包，支持按项目、指派人、状态筛选'''
    filters = []
    if params.project_id:
        filters.append(f'{{"project":{{"operator":"=","values":["{params.project_id}"]}}}}')
    if params.assignee:
        filters.append(f'{{"assignee":{{"operator":"=","values":["{params.assignee}"]}}}}')
    if params.status:
        filters.append(f'{{"status":{{"operator":"=","values":["{params.status}"]}}}}')
    
    endpoint = f"work_packages?pageSize={params.limit}&offset={params.offset}"
    if filters:
        endpoint += f"&filters=[{','.join(filters)}]"
    
    try:
        data = await _api_request(endpoint)
    except Exception as e:
        return _handle_error(e)
    wps = data.get("_embedded", {}).get("elements", [])
    total = data.get("total", 0)
    
    if not wps:
        return "没有找到工作包"
    
    if params.response_format == ResponseFormat.JSON:
        return json.dumps({"total": total, "items": [{"id": w["id"], "subject": w["subject"], "type": w["_links"]["type"]["title"], "status": w["_links"]["status"]["title"]} for w in wps]}, ensure_ascii=False, indent=2)
    
    lines = [f"# 工作包列表 (共 {total} 个)", ""]
    for w in wps:
        status = w["_links"]["status"]["title"]
        wp_type = w["_links"]["type"]["title"]
        lines.append(f"- **#{w['id']}** {w['subject']} [{wp_type}] - {status}")
    return "\n".join(lines)


@mcp.tool(name="openproject_get_work_package", annotations={"readOnlyHint": True, "idempotentHint": True})
async def get_work_package(params: GetWorkPackageInput) -> str:
    '''获取工作包详情'''
    try:
        data = await _api_request(f"work_packages/{params.work_package_id}")
    except Exception as e:
        return _handle_error(e)
    
    if params.response_format == ResponseFormat.JSON:
        return json.dumps(data, ensure_ascii=False, indent=2)
    
    lines = [
        f"# #{data['id']} {data['subject']}",
        f"- **类型**: {data['_links']['type']['title']}",
        f"- **状态**: {data['_links']['status']['title']}",
        f"- **优先级**: {data['_links']['priority']['title']}",
    ]
    if data["_links"].get("assignee", {}).get("title"):
        lines.append(f"- **指派人**: {data['_links']['assignee']['title']}")
    if data.get("startDate"):
        lines.append(f"- **开始日期**: {data['startDate']}")
    if data.get("dueDate"):
        lines.append(f"- **截止日期**: {data['dueDate']}")
    if data.get("description", {}).get("raw"):
        lines.append(f"\n## 描述\n{data['description']['raw']}")
    return "\n".join(lines)


@mcp.tool(name="openproject_get_schema", annotations={"readOnlyHint": True, "idempotentHint": True})
async def get_schema(params: GetSchemaInput) -> str:
    '''获取项目+类型的工作包 schema，查看必填字段和允许值'''
    try:
        data = await _api_request(f"work_packages/schemas/{params.project_id}-{params.type_id}")
    except Exception as e:
        return _handle_error(e)
    
    lines = [f"# Schema: 项目 {params.project_id} + 类型 {params.type_id}", "", "## 必填字段", ""]
    
    for key, value in data.items():
        if isinstance(value, dict) and value.get("required") and key.startswith("customField"):
            name = value.get("name", key)
            field_type = value.get("type", "unknown")
            lines.append(f"- **{key}** ({name}): {field_type}")
            
            # 获取允许值
            allowed_href = value.get("_links", {}).get("allowedValues", {}).get("href")
            if allowed_href:
                lines.append(f"  - 允许值 API: `{allowed_href}`")
    
    return "\n".join(lines)


@mcp.tool(name="openproject_create_work_package", annotations={"readOnlyHint": False, "destructiveHint": False, "idempotentHint": False})
async def create_work_package(params: CreateWorkPackageInput) -> str:
    '''创建新的工作包
    
    tech-team 项目必填自定义字段:
    - customField1 (Channel): 如 603=SSS-3P
    - customField9 (PIC): 用户ID
    - customField16 (Requestor): 用户ID  
    - customField54 (Theme): 如 245=Improvement
    '''
    payload = {
        "subject": params.subject,
        "_links": {
            "type": {"href": f"/api/v3/types/{params.type_id}"},
            "priority": {"href": f"/api/v3/priorities/{params.priority_id}"}
        }
    }
    
    if params.description:
        payload["description"] = {"raw": params.description}
    if params.start_date:
        payload["startDate"] = params.start_date
    if params.due_date:
        payload["dueDate"] = params.due_date
    if params.assignee_id:
        payload["_links"]["assignee"] = {"href": f"/api/v3/users/{params.assignee_id}"}
    if params.responsible_id:
        payload["_links"]["responsible"] = {"href": f"/api/v3/users/{params.responsible_id}"}
    if params.status_id:
        payload["_links"]["status"] = {"href": f"/api/v3/statuses/{params.status_id}"}
    
    # 处理自定义字段
    if params.custom_fields:
        for cf in params.custom_fields:
            field_key = f"customField{cf.field_id}"
            if cf.is_array:
                # 多选字段
                values = [v.strip() for v in cf.value.split(",")]
                payload["_links"][field_key] = [{"href": f"/api/v3/custom_options/{v}"} for v in values]
            elif cf.value.isdigit() and cf.field_id in [9, 16, 18, 51, 52, 62, 66, 117, 149, 168]:
                # 用户类型字段
                payload["_links"][field_key] = {"href": f"/api/v3/users/{cf.value}"}
            else:
                # 选项类型字段
                payload["_links"][field_key] = {"href": f"/api/v3/custom_options/{cf.value}"}
    
    try:
        data = await _api_request(f"projects/{params.project_id}/work_packages", method="POST", json_data=payload)
    except Exception as e:
        return _handle_error(e)
    
    if params.response_format == ResponseFormat.JSON:
        return json.dumps(data, ensure_ascii=False, indent=2)
    
    return f"✅ 工作包创建成功！\n- **ID**: #{data['id']}\n- **标题**: {data['subject']}\n- **链接**: {BASE_URL}/work_packages/{data['id']}"


if __name__ == "__main__":
    mcp.run()


def main():
    '''入口函数，供 pyproject.toml scripts 调用'''
    mcp.run()
