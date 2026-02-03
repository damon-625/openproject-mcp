# OpenProject MCP Server

亚米 OpenProject 项目管理系统 MCP 集成服务。

## 快速使用

### 从 GitHub 安装

```json
{
  "mcpServers": {
    "openproject": {
      "command": "uvx",
      "args": [
        "--from", 
         "git+https://github.com/damon-625/mcp_tools#subdirectory=openproject_mcp",
        "openproject-mcp"
      ],
      "env": {
        "OPENPROJECT_BASE_URL": "https://openproject.yamibuy.net",
        "OPENPROJECT_API_KEY": "your-api-key"
      }
    }
  }
}
```

### 本地运行

```json
{
  "mcpServers": {
    "openproject": {
      "command": "python",
      "args": ["-m", "openproject_mcp.server"],
      "cwd": "path/to/mcp_tools/openproject_mcp/src",
      "env": {
        "OPENPROJECT_BASE_URL": "https://openproject.yamibuy.net",
        "OPENPROJECT_API_KEY": "your-api-key"
      }
    }
  }
}
```

## 工具列表

| 工具 | 用途 |
|------|------|
| `openproject_list_projects` | 列出所有项目 |
| `openproject_get_project` | 获取项目详情 |
| `openproject_list_work_packages` | 列出工作包（支持筛选） |
| `openproject_get_work_package` | 获取工作包详情 |
| `openproject_get_schema` | 获取必填字段配置 |
| `openproject_create_work_package` | 创建工作包 |

## 创建工作包

先用 `openproject_get_schema` 查询必填字段，然后传入 `custom_fields`。
