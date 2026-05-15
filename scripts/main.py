"""
GitLab Skill 入口
提供 Merge Request 查询、合并、评论、审核等功能
"""

import os
import sys
import json
import subprocess
import requests
from urllib.parse import quote

# 使用当前工作目录作为项目根目录
project_root = os.getcwd()

# 加载 .env 文件（只读，不创建不修改）
env_file = os.path.join(project_root, '.env')
if os.path.exists(env_file):
    print(f"📄 加载项目环境变量: {env_file}")
    with open(env_file, 'r') as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith('#') and '=' in line:
                key, value = line.split('=', 1)
                key = key.strip()
                value = value.strip()
                if value and key not in os.environ:
                    os.environ[key] = value
else:
    print("ℹ️ 未找到项目级 .env 文件，使用系统环境变量")


# ============================================================
# 配置加载
# ============================================================

def get_config_paths():
    """
    获取配置文件路径
    配置路径由 IDE/大模型通过环境变量传入，无需扫描或推断
    """
    global_configs = []
    project_configs = []
    
    # 优先使用环境变量传入的路径
    global_config = os.environ.get('GITLAB_SKILL_GLOBAL_CONFIG')
    if global_config:
        global_configs.append(global_config)
    
    project_config = os.environ.get('GITLAB_SKILL_PROJECT_CONFIG')
    if project_config:
        project_configs.append(project_config)
    
    return global_configs, project_configs


def load_project_config():
    """加载项目配置文件（支持项目级和全局配置）"""
    global_configs, project_configs = get_config_paths()
    
    # 1. 先尝试项目级配置
    for config_path in project_configs:
        if os.path.exists(config_path):
            try:
                with open(config_path, 'r', encoding='utf-8') as f:
                    print(f"📋 加载项目配置: {config_path}")
                    return json.load(f)
            except Exception as e:
                print(f"⚠️ 配置文件读取失败 {config_path}: {e}")
    
    # 2. 再尝试全局配置
    for config_path in global_configs:
        if os.path.exists(config_path):
            try:
                with open(config_path, 'r', encoding='utf-8') as f:
                    print(f"📋 加载全局配置: {config_path}")
                    return json.load(f)
            except Exception as e:
                print(f"⚠️ 配置文件读取失败 {config_path}: {e}")
    
    return {"gitlab": {}, "projects": {}}


# ============================================================
# GitLab API 客户端
# ============================================================

class GitLabAPI:
    """GitLab API 客户端"""
    
    def __init__(self):
        self.base_url = self._get_required_env('GITLAB_URL').rstrip('/')
        self.token = self._get_required_env('GITLAB_TOKEN')
        self.headers = {'PRIVATE-TOKEN': self.token}
    
    def _get_required_env(self, key):
        """获取必需的环境变量，不存在则报错"""
        value = os.environ.get(key)
        if not value:
            raise ValueError(
                f"❌ 缺少必需的环境变量: {key}\n"
                f"请在 .env 文件或系统环境变量中设置。\n"
                f"  - .env 文件位置: {project_root}/.env\n"
                f"  - 或设置: os.environ['{key}'] = 'your_value'"
            )
        return value
    
    def _request(self, method, path, params=None, json_data=None):
        """发送 GitLab API 请求"""
        url = f"{self.base_url}/api/v4{path}"
        try:
            response = requests.request(
                method, url,
                headers=self.headers,
                params=params,
                json=json_data,
                timeout=30
            )
            response.raise_for_status()
            
            if response.status_code == 204:
                return {"success": True}
            
            return response.json()
        except requests.exceptions.HTTPError as e:
            error_detail = ""
            try:
                error_detail = response.json().get('message', response.text)
            except:
                error_detail = response.text
            return {"error": f"HTTP {response.status_code}: {error_detail}"}
        except requests.exceptions.ConnectionError:
            return {"error": f"无法连接到 GitLab 服务器: {self.base_url}"}
        except Exception as e:
            return {"error": f"请求失败: {str(e)}"}
    
    def get(self, path, params=None):
        return self._request('GET', path, params=params)
    
    def post(self, path, json_data=None):
        return self._request('POST', path, json_data=json_data)
    
    def put(self, path, json_data=None):
        return self._request('PUT', path, json_data=json_data)


def get_gitlab_api():
    """获取 GitLab API 客户端实例"""
    return GitLabAPI()


# ============================================================
# project_id 推断
# ============================================================

def get_project_id_from_git():
    """从当前 git 仓库推断 GitLab 项目 ID"""
    try:
        result = subprocess.run(
            ['git', 'config', '--get', 'remote.origin.url'],
            capture_output=True, text=True, cwd=project_root
        )
        if result.returncode != 0:
            return None
        
        remote_url = result.stdout.strip()
        # 从 SSH URL 推断: git@gitlab.code.mob.com:group/project.git
        # 从 HTTP URL 推断: http://gitlab.code.mob.com/group/project.git
        gitlab_url = os.environ.get('GITLAB_URL', '')
        gitlab_host = gitlab_url.replace('http://', '').replace('https://', '').rstrip('/')
        
        # 提取项目路径
        if gitlab_host in remote_url:
            if remote_url.startswith('git@'):
                # SSH: git@host:group/project.git
                path = remote_url.split(':', 1)[1].replace('.git', '')
            else:
                # HTTP: http://host/group/project.git
                path = remote_url.split(gitlab_host, 1)[1].lstrip('/').replace('.git', '')
            
            # 通过路径查找项目 ID
            api = get_gitlab_api()
            encoded_path = quote(path, safe='')
            result = api.get(f"/projects/{encoded_path}")
            if 'id' in result:
                return result['id']
        
        return None
    except Exception:
        return None


def resolve_project_id(params):
    """解析 project_id，优先级：参数 > 配置文件 > git 推断"""
    # 1. 从参数获取
    if params.get('project_id'):
        return params['project_id']
    
    # 2. 从配置文件获取
    config = load_project_config()
    default_id = config.get('gitlab', {}).get('default_project_id')
    if default_id:
        return default_id
    
    # 3. 从 git 仓库推断
    project_id = get_project_id_from_git()
    if project_id:
        return project_id
    
    raise ValueError(
        "❌ 无法确定 GitLab 项目 ID。\n"
        "请通过以下方式之一提供：\n"
        "  1. 在参数中传入 project_id\n"
        "  2. 在配置文件中设置 default_project_id\n"
        "  3. 在项目目录下执行（从 git remote 推断）"
    )


# ============================================================
# 功能函数
# ============================================================

def list_merge_requests(params):
    """查询项目的 Merge Request 列表"""
    api = get_gitlab_api()
    project_id = resolve_project_id(params)
    
    query_params = {}
    if params.get('state'):
        query_params['state'] = params['state']
    else:
        query_params['state'] = 'opened'
    
    if params.get('source_branch'):
        query_params['source_branch'] = params['source_branch']
    if params.get('target_branch'):
        query_params['target_branch'] = params['target_branch']
    if params.get('search'):
        query_params['search'] = params['search']
    if params.get('page'):
        query_params['page'] = params['page']
    if params.get('per_page'):
        query_params['per_page'] = params['per_page']
    
    result = api.get(f"/projects/{project_id}/merge_requests", query_params)
    
    if isinstance(result, list):
        print(f"\n📋 找到 {len(result)} 个 Merge Request:")
        for mr in result:
            state_icon = {'opened': '🟢', 'merged': '🟣', 'closed': '🔴'}.get(mr.get('state', ''), '⚪')
            print(f"   {state_icon} !{mr.get('iid')} - {mr.get('title')}")
            print(f"      {mr.get('source_branch')} → {mr.get('target_branch')} | 作者: {mr.get('author', {}).get('name', 'N/A')}")
    
    return result


def get_merge_request(params):
    """查看某个 Merge Request 的详细信息"""
    mr_iid = params.get('mr_iid')
    if not mr_iid:
        return {"error": "❌ 缺少必填参数: mr_iid"}
    
    api = get_gitlab_api()
    project_id = resolve_project_id(params)
    
    result = api.get(f"/projects/{project_id}/merge_requests/{mr_iid}")
    
    if 'error' not in result:
        print(f"\n📋 Merge Request !{mr_iid} 详情:")
        print(f"   标题: {result.get('title')}")
        print(f"   状态: {result.get('state')}")
        print(f"   分支: {result.get('source_branch')} → {result.get('target_branch')}")
        print(f"   作者: {result.get('author', {}).get('name', 'N/A')}")
        print(f"   创建时间: {result.get('created_at')}")
        print(f"   更新时间: {result.get('updated_at')}")
        if result.get('description'):
            print(f"   描述: {result.get('description')[:200]}")
    
    return result


def get_merge_request_changes(params):
    """获取 Merge Request 的代码变更（diff）"""
    mr_iid = params.get('mr_iid')
    if not mr_iid:
        return {"error": "❌ 缺少必填参数: mr_iid"}
    
    api = get_gitlab_api()
    project_id = resolve_project_id(params)
    
    result = api.get(f"/projects/{project_id}/merge_requests/{mr_iid}/changes")
    
    if 'error' not in result:
        print(f"\n📝 MR !{mr_iid} 代码变更:")
        print(f"   变更文件数: {len(result.get('changes', []))}")
        
        changes = result.get('changes', [])
        for i, change in enumerate(changes, 1):
            old_path = change.get('old_path', 'N/A')
            new_path = change.get('new_path', 'N/A')
            print(f"\n   {i}. {old_path} → {new_path}")
            print(f"      变更: +{change.get('new_line', 0)}/-{change.get('old_line', 0)}")
            
            # 显示 diff 内容（如果不太长）
            diff = change.get('diff', '')
            if diff and len(diff) < 2000:
                print(f"      Diff:")
                for line in diff.split('\n')[:20]:  # 只显示前 20 行
                    if line.startswith('+'):
                        print(f"        \033[32m{line}\033[0m")
                    elif line.startswith('-'):
                        print(f"        \033[31m{line}\033[0m")
                    elif line.startswith('@@'):
                        print(f"        \033[36m{line}\033[0m")
                    else:
                        print(f"        {line}")
                if len(diff.split('\n')) > 20:
                    print(f"        ... (仅显示前 20 行)")
    
    return result


def merge_merge_request(params):
    """执行 Merge Request 的合并操作"""
    mr_iid = params.get('mr_iid')
    if not mr_iid:
        return {"error": "❌ 缺少必填参数: mr_iid"}
    
    api = get_gitlab_api()
    project_id = resolve_project_id(params)
    
    merge_data = {}
    if params.get('should_remove_source_branch') is not None:
        merge_data['should_remove_source_branch'] = params['should_remove_source_branch']
    if params.get('merge_when_pipeline_succeeds') is not None:
        merge_data['merge_when_pipeline_succeeds'] = params['merge_when_pipeline_succeeds']
    if params.get('squash') is not None:
        merge_data['squash'] = params['squash']
    if params.get('squash_commit_message'):
        merge_data['squash_commit_message'] = params['squash_commit_message']
    
    print(f"\n🔀 正在合并 MR !{mr_iid}...")
    result = api.put(f"/projects/{project_id}/merge_requests/{mr_iid}/merge", merge_data)
    
    if 'error' not in result:
        print(f"✅ MR !{mr_iid} 合并成功！")
        print(f"   合并分支: {result.get('source_branch')} → {result.get('target_branch')}")
    else:
        print(f"❌ MR !{mr_iid} 合并失败: {result.get('error')}")
    
    return result


def comment_merge_request(params):
    """对 Merge Request 添加评论"""
    mr_iid = params.get('mr_iid')
    body = params.get('body')
    
    if not mr_iid:
        return {"error": "❌ 缺少必填参数: mr_iid"}
    if not body:
        return {"error": "❌ 缺少必填参数: body"}
    
    api = get_gitlab_api()
    project_id = resolve_project_id(params)
    
    comment_data = {'body': body}
    if params.get('position'):
        comment_data['position'] = params['position']
    
    print(f"\n💬 正在 MR !{mr_iid} 添加评论...")
    result = api.post(f"/projects/{project_id}/merge_requests/{mr_iid}/notes", comment_data)
    
    if 'error' not in result:
        print(f"✅ 评论添加成功！")
    else:
        print(f"❌ 评论添加失败: {result.get('error')}")
    
    return result


def approve_merge_request(params):
    """审核（批准）Merge Request"""
    mr_iid = params.get('mr_iid')
    if not mr_iid:
        return {"error": "❌ 缺少必填参数: mr_iid"}
    
    api = get_gitlab_api()
    project_id = resolve_project_id(params)
    
    print(f"\n👍 正在审核 MR !{mr_iid}...")
    result = api.post(f"/projects/{project_id}/merge_requests/{mr_iid}/approve")
    
    if 'error' not in result:
        print(f"✅ MR !{mr_iid} 审核通过！")
    else:
        print(f"❌ 审核失败: {result.get('error')}")
    
    return result


def unapprove_merge_request(params):
    """撤回 Merge Request 的审核（取消批准）"""
    mr_iid = params.get('mr_iid')
    if not mr_iid:
        return {"error": "❌ 缺少必填参数: mr_iid"}
    
    api = get_gitlab_api()
    project_id = resolve_project_id(params)
    
    print(f"\n👎 正在撤回 MR !{mr_iid} 的审核...")
    result = api.post(f"/projects/{project_id}/merge_requests/{mr_iid}/unapprove")
    
    if 'error' not in result:
        print(f"✅ MR !{mr_iid} 审核已撤回！")
    else:
        print(f"❌ 撤回审核失败: {result.get('error')}")
    
    return result


def list_projects(params):
    """列出可访问的 GitLab 项目"""
    api = get_gitlab_api()
    
    query_params = {}
    if params.get('search'):
        query_params['search'] = params['search']
    if params.get('page'):
        query_params['page'] = params['page']
    else:
        query_params['page'] = 1
    if params.get('per_page'):
        query_params['per_page'] = params['per_page']
    else:
        query_params['per_page'] = 20
    
    result = api.get("/projects", query_params)
    
    if isinstance(result, list):
        print(f"\n📋 找到 {len(result)} 个项目:")
        for proj in result:
            print(f"   ID: {proj.get('id')} | {proj.get('name_with_namespace')}")
            print(f"   URL: {proj.get('web_url')}")
    
    return result
