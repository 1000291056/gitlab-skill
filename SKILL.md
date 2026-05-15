---
name: gitlab
description: 查询 GitLab Merge Request、查看 MR 详情、执行 Merge、添加评论和审核。当用户提到 GitLab、MR、Merge Request、代码合并、代码审查时使用此 Skill。
---

# GitLab Skill

## ⚠️ 调用前必读（重要！）

**在调用本 Skill 之前，请务必：**

1. ✅ **完整阅读本 SKILL.md 文档**
   - 理解 Skill 的设计意图和参数处理逻辑
   - 了解敏感字段只能从环境变量读取

2. ✅ **检查环境变量配置**
   - 确认 GitLab 服务器地址、Token 已设置
   - 确认配置文件路径已正确设置

3. ✅ **不要想当然地传参**
   - 不要传入标记为敏感字段的参数
   - 遵循 Skill 的设计规范

4. ✅ **理解核心设计原则**
   - 敏感字段（Token）**只能**从环境变量读取
   - `.env` 文件**只读**，禁止创建或修改
   - 配置路径通过环境变量传入

---

## ⚠️ 重要说明

**本 Skill 是 AI Agent 内部函数库，不是命令行工具！**

### 🔑 调用前必须设置环境变量

**重要**：在调用 Skill 函数之前，必须先设置环境变量！

#### 环境变量读取优先级

1. **项目根目录的 `.env` 文件**（强烈推荐）
   - 位置：`项目根目录/.env`
   - ⚠️ **只读**：如果文件不存在，**不要创建或修改它**
   - 如果文件不存在，继续读取系统环境变量

2. **系统环境变量**
   - 如果 `.env` 文件不存在或没有设置某些变量，使用系统环境变量

3. **读不到就报错**
   - 如果必需参数在 `.env` 和系统环境变量中都找不到，抛出异常

#### ⚠️ 重要规则

- ❌ **禁止创建或修改 `.env` 文件**
- ❌ **禁止在代码中创建 `.env` 文件**
- ✅ 只读取已存在的 `.env` 文件
- ✅ 如果 `.env` 不存在，提示用户设置系统环境变量

#### 必需的环境变量

| 变量名 | 必填 | 说明 |
|--------|------|------|
| `GITLAB_URL` | ✅ | GitLab 服务器地址（如 `http://gitlab.code.mob.com`） |
| `GITLAB_TOKEN` | ✅ | GitLab Private Token（敏感字段，只能从环境变量读取） |
| `GITLAB_SKILL_GLOBAL_CONFIG` | ❌ | 全局配置文件路径 |
| `GITLAB_SKILL_PROJECT_CONFIG` | ❌ | 项目配置文件路径 |

#### 环境变量设置示例

**方式 1：项目级 .env 文件**（推荐）
```bash
# 项目根目录/.env
GITLAB_URL=http://gitlab.code.mob.com
GITLAB_TOKEN=your_gitlab_private_token
```

**方式 2：系统环境变量**
```python
import os

os.environ['GITLAB_URL'] = 'http://gitlab.code.mob.com'
os.environ['GITLAB_TOKEN'] = 'your_gitlab_private_token'
os.environ['GITLAB_SKILL_GLOBAL_CONFIG'] = '<user_home>/.qoder/skills/gitlab-skill/config/project.json'
os.environ['GITLAB_SKILL_PROJECT_CONFIG'] = '<project_path>/.qoder/skills/gitlab-skill/config/project.json'
```

### ⚠️ 敏感字段规则

- 所有敏感字段（Token、密码等）**只能从环境变量读取**
- **不要**在 `params` 中传入敏感字段，明文会显示在日志中
- Skill 会自动从环境变量读取敏感字段

### ⚠️ 参数获取规则（重要！）

**优先级顺序**（必须严格遵守）：

1. **优先从对话获取** - 用户当前对话中提供的参数值
2. **其次读配置文件** - 从 project.json 读取参数定义和默认值
3. **禁止使用记忆** - ❌ 不要从历史对话记忆中读取参数值

**参数传入规则**：

1. ❌ **禁止传入配置中不存在的参数**
2. ✅ **必填参数必须传，且优先从对话获取**
3. ✅ **非必填参数可以使用默认值**

**必填参数处理规则（强制执行）**：

- 如果某个参数在函数说明中标注为 **必填**（如 `mr_iid`）：
  1. 先在当前对话中查找用户是否已提供该值
  2. 如果对话中没有提供，**必须停下来明确询问用户**，等待用户输入
  3. ❌ **绝对禁止猜测、编造或使用假默认值**
  4. 如果函数返回"缺少必填参数"错误，必须把错误信息展示给用户，并询问该参数的值

**示例**：
```python
# 错误做法 ❌
# 用户没说 mr_iid，大模型自己编了一个
main.get_merge_request({"mr_iid": 1})  # 如果用户没说，不能自己猜

# 正确做法 ✅
# 如果用户没说 mr_iid，停下来问：
# "请提供要查看的 MR 编号（mr_iid），例如：1"
# 等待用户回复后，再调用函数
```

---

## 功能列表

### 1️⃣ list_merge_requests

查询项目的 Merge Request 列表

参数：
- project_id (int, 可选): GitLab 项目 ID（如未提供，从配置文件或当前 git 仓库推断）
- state (str, 可选): MR 状态筛选，可选值：`opened`、`closed`、`merged`、`all`，默认 `opened`
- source_branch (str, 可选): 源分支筛选
- target_branch (str, 可选): 目标分支筛选
- search (str, 可选): 搜索关键词（标题/描述）
- page (int, 可选): 页码，默认 1
- per_page (int, 可选): 每页数量，默认 20

示例：
```python
import os
import sys

os.environ['GITLAB_SKILL_GLOBAL_CONFIG'] = '<user_home>/.qoder/skills/gitlab-skill/config/project.json'
os.environ['GITLAB_SKILL_PROJECT_CONFIG'] = '<project_path>/.qoder/skills/gitlab-skill/config/project.json'

sys.path.insert(0, '<user_home>/.qoder/skills/gitlab-skill/scripts')
import main

result = main.list_merge_requests({
    "state": "opened"
})
```

### 2️⃣ get_merge_request

查看某个 Merge Request 的详细信息

参数：
- project_id (int, 可选): GitLab 项目 ID
- mr_iid (int, 必填): MR 的 IID（项目内部编号）

示例：
```python
result = main.get_merge_request({
    "mr_iid": 42
})
```

### 3️⃣ get_merge_request_changes

获取 Merge Request 的代码变更（diff），用于 Code Review

参数：
- project_id (int, 可选): GitLab 项目 ID
- mr_iid (int, 必填): MR 的 IID

示例：
```python
result = main.get_merge_request_changes({
    "mr_iid": 42
})
```

### 4️⃣ merge_merge_request

执行 Merge Request 的合并操作

参数：
- project_id (int, 可选): GitLab 项目 ID
- mr_iid (int, 必填): MR 的 IID
- should_remove_source_branch (bool, 可选): 合并后是否删除源分支，默认 false
- merge_when_pipeline_succeeds (bool, 可选): Pipeline 成功后自动合并，默认 false
- squash (bool, 可选): 是否 Squash 合并，默认 false
- squash_commit_message (str, 可选): Squash 合并的 commit 消息

示例：
```python
result = main.merge_merge_request({
    "mr_iid": 42,
    "should_remove_source_branch": True
})
```

### 5️⃣ comment_merge_request

对 Merge Request 添加评论

参数：
- project_id (int, 可选): GitLab 项目 ID
- mr_iid (int, 必填): MR 的 IID
- body (str, 必填): 评论内容
- position (dict, 可选): 行内评论位置

示例：
```python
result = main.comment_merge_request({
    "mr_iid": 42,
    "body": "LGTM! 代码审查通过。"
})
```

### 6️⃣ approve_merge_request

审核（批准）Merge Request

参数：
- project_id (int, 可选): GitLab 项目 ID
- mr_iid (int, 必填): MR 的 IID

示例：
```python
result = main.approve_merge_request({
    "mr_iid": 42
})
```

### 7️⃣ unapprove_merge_request

撤回 Merge Request 的审核（取消批准）

参数：
- project_id (int, 可选): GitLab 项目 ID
- mr_iid (int, 必填): MR 的 IID

示例：
```python
result = main.unapprove_merge_request({
    "mr_iid": 42
})
```

### 8️⃣ list_projects

列出可访问的 GitLab 项目

参数：
- search (str, 可选): 搜索项目名称
- page (int, 可选): 页码，默认 1
- per_page (int, 可选): 每页数量，默认 20

示例：
```python
result = main.list_projects({
    "search": "push"
})
```

---

## 自动推断逻辑

Skill 会自动推断以下信息，无需手动提供：

- **project_id**: 从当前 git 仓库的远程地址自动推断
- **GITLAB_URL**: 从 `.env` 或系统环境变量读取
- **GITLAB_TOKEN**: 从 `.env` 或系统环境变量读取（敏感字段）

---

## 项目配置文件

配置文件位于 `config/project.json`，格式如下：

```json
{
  "gitlab": {
    "default_project_id": null
  },
  "projects": {
    "项目名": {
      "project_id": 123,
      "default_target_branch": "main",
      "aliases": ["项目别名"]
    }
  }
}
```
