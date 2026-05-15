# GitLab Skill

查询 GitLab Merge Request、查看详情、执行合并、添加评论和审核。

## 安装位置

**用户级安装（全局）**：
```
~/.qoder/skills/gitlab-skill/          # Qoder
~/.cursor/skills/gitlab-skill/         # Cursor
~/.vscode/extensions/gitlab-skill/     # VS Code
```

**项目级安装**：
```
项目根目录/.qoder/skills/gitlab-skill/          # Qoder
项目根目录/.cursor/skills/gitlab-skill/         # Cursor
项目根目录/.vscode/extensions/gitlab-skill/     # VS Code
```

## 依赖

```bash
pip install requests
```

## 环境变量配置

### 环境变量读取优先级

1. **项目根目录的 `.env` 文件**（强烈推荐）
   - ⚠️ **只读**：如果文件不存在，**不要创建或修改它**

2. **系统环境变量**

3. **读不到就报错**

### ⚠️ 重要规则

- ❌ **禁止创建或修改 `.env` 文件**
- ✅ 只读取已存在的 `.env` 文件

#### 方式 A：系统环境变量

```bash
# GitLab Configuration
export GITLAB_URL=http://gitlab.code.mob.com
export GITLAB_TOKEN=your_gitlab_private_token
```

⚠️ **重要提示**：
- 敏感字段（Token 等）**不要**在调用 Skill 的 `params` 中传入
- 因为明文会显示在日志和输出中，不安全
- 必须在调用前设置环境变量，Skill 会自动从环境变量读取

#### 方式 B：项目级 .env

```bash
# 项目根目录/.env
GITLAB_URL=http://gitlab.code.mob.com
GITLAB_TOKEN=your_gitlab_private_token
```

⚠️ **重要提示**：
- 敏感字段（Token 等）**不要**在调用 Skill 的 `params` 中传入
- 因为明文会显示在日志和输出中，不安全
- 必须在调用前设置环境变量，Skill 会自动从环境变量读取

#### 环境变量说明

| 变量名 | 必填 | 说明 | 示例值 |
|--------|------|------|--------|
| `GITLAB_URL` | ✅ | GitLab 服务器地址 | `http://gitlab.code.mob.com` |
| `GITLAB_TOKEN` | ✅ | GitLab Private Token | `glpat-xxxx` |
| `GITLAB_SKILL_GLOBAL_CONFIG` | ❌ | 全局配置文件路径 | `~/.qoder/skills/gitlab-skill/config/project.json` |
| `GITLAB_SKILL_PROJECT_CONFIG` | ❌ | 项目配置文件路径 | `项目/.qoder/skills/gitlab-skill/config/project.json` |

#### 参数获取规则

**优先级顺序**：
1. 优先从**当前对话**获取参数值
2. 其次从**配置文件** (project.json) 读取参数定义和默认值
3. **禁止使用历史记忆**中的参数值

**重要规则**：

1. ❌ **禁止传入配置中不存在的参数**

2. ✅ **required: true 的参数必须从对话获取**
   - 只能从当前对话中获取，不能使用默认值
   - ⚠️ **如果 required 参数未提供，Skill 会报错并终止任务**

3. ✅ **非 required 参数可以使用默认值**

## 功能列表

| 功能 | 说明 |
|------|------|
| `list_merge_requests` | 查询 MR 列表，支持按状态/分支筛选 |
| `get_merge_request` | 查看 MR 详情 |
| `get_merge_request_changes` | 查看 MR 代码变更（diff） |
| `merge_merge_request` | 执行 MR 合并 |
| `comment_merge_request` | 添加 MR 评论 |
| `approve_merge_request` | 审核（批准）MR |
| `unapprove_merge_request` | 撤回 MR 审核 |
| `list_projects` | 列出 GitLab 项目 |

## 使用示例

### 查询 Opened 的 MR

```python
import os
import sys

os.environ['GITLAB_URL'] = 'http://gitlab.code.mob.com'
os.environ['GITLAB_TOKEN'] = 'your_token'
os.environ['GITLAB_SKILL_GLOBAL_CONFIG'] = '<user_home>/.qoder/skills/gitlab-skill/config/project.json'

sys.path.insert(0, '<user_home>/.qoder/skills/gitlab-skill/scripts')
import main

result = main.list_merge_requests({"state": "opened"})
```

### 查看 MR 详情

```python
result = main.get_merge_request({"mr_iid": 42})
```

### 执行合并

```python
result = main.merge_merge_request({
    "mr_iid": 42,
    "should_remove_source_branch": True
})
```

### 添加评论

```python
result = main.comment_merge_request({
    "mr_iid": 42,
    "body": "LGTM! 代码审查通过。"
})
```

### 审核 MR

```python
result = main.approve_merge_request({"mr_iid": 42})
```

## 获取 GitLab Token

1. 登录 GitLab：http://gitlab.code.mob.com
2. 进入 **Settings → Access Tokens**
3. 创建一个新 Token，勾选所需权限：
   - `api`：完整 API 访问
   - `read_api`：只读 API 访问
4. 复制 Token 到 `.env` 文件或系统环境变量
