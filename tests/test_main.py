import os
import tempfile
import unittest
import yaml
from unittest.mock import patch

class TestMainConfigDefense(unittest.TestCase):
    def test_sources_yaml_empty_settings_defense(self):
        # 验证 settings: null 或 smart_pool: null 时不会抛出 AttributeError
        empty_settings_yaml = """
sources:
  - name: test_source
    url: https://example.com/sub
settings: null
"""
        data = yaml.safe_load(empty_settings_yaml) or {}
        smart_pool_settings = (data.get('settings') or {}).get('smart_pool', {}) or {}
        self.assertEqual(smart_pool_settings, {})

        empty_smart_pool_yaml = """
sources: []
settings:
  smart_pool: null
"""
        data2 = yaml.safe_load(empty_smart_pool_yaml) or {}
        smart_pool_settings2 = (data2.get('settings') or {}).get('smart_pool', {}) or {}
        self.assertEqual(smart_pool_settings2, {})

    def test_normalize_private_sources(self):
        from main import _normalize_private_sources

        # 1. 验证 private_sources 为纯 List 格式时正常兼容并标记 is_private=True
        list_yaml = """
- name: priv1
  url: https://example.com/p1
- name: priv2
  url: https://example.com/p2
"""
        lp_sources = _normalize_private_sources(yaml.safe_load(list_yaml))
        self.assertEqual(len(lp_sources), 2)
        self.assertEqual(lp_sources[0]['name'], 'priv1')
        self.assertTrue(lp_sources[0]['is_private'])
        self.assertTrue(lp_sources[1]['is_private'])

        # 2. 验证 private_sources 为空或 None 时正常防崩
        self.assertEqual(_normalize_private_sources(yaml.safe_load("")), [])
        self.assertEqual(_normalize_private_sources(None), [])
        self.assertEqual(_normalize_private_sources("invalid string"), [])

        # 3. 验证 private_sources 为常规 Dict 格式
        dict_yaml = """
sources:
  - name: priv_dict
    url: https://example.com/dict
"""
        dict_sources = _normalize_private_sources(yaml.safe_load(dict_yaml))
        self.assertEqual(len(dict_sources), 1)
        self.assertEqual(dict_sources[0]['name'], 'priv_dict')
        self.assertTrue(dict_sources[0]['is_private'])

        # 4. 验证显式配置 is_private: false 时尊重配置，按普通源汇总（缺省/null 仍默认为 True）
        mixed_yaml = """
sources:
  - name: hidden_normal
    url: https://example.com/normal
    is_private: false
  - name: default_priv
    url: https://example.com/priv
  - name: null_priv
    url: https://example.com/null_priv
    is_private:
"""
        mixed_sources = _normalize_private_sources(yaml.safe_load(mixed_yaml))
        self.assertEqual(len(mixed_sources), 3)
        self.assertFalse(mixed_sources[0]['is_private'])
        self.assertTrue(mixed_sources[0]['_hide_url'])
        self.assertTrue(mixed_sources[1]['is_private'])
        self.assertTrue(mixed_sources[1]['_hide_url'])
        self.assertTrue(mixed_sources[2]['is_private'])
        self.assertTrue(mixed_sources[2]['_hide_url'])

    def test_main_keeps_existing_output_when_all_nodes_are_invalid(self):
        import asyncio
        import tempfile
        from pathlib import Path
        from unittest.mock import AsyncMock, patch
        from core.parser import Node
        import main

        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            (root / "sources.yaml").write_text("sources:\n  - name: test\n    url: https://example.com/sub\n", encoding="utf-8")
            output = root / "list.meta.yml"
            output.write_text("existing-subscription", encoding="utf-8")
            invalid_node = Node({
                "name": "invalid-local", "type": "ss", "server": "127.0.0.1", "port": 443,
                "cipher": "aes-128-gcm", "password": "secret"
            })
            async def run_test():
                import os
                old_cwd = os.getcwd()
                os.chdir(root)
                try:
                    with patch("main.parallel_fetch", new=AsyncMock(return_value=([invalid_node], [{"name": "test", "nodes": [invalid_node], "is_private": False, "ok": True}]))), \
                         patch("main.TEMPLATE_FILE", str(Path(__file__).resolve().parents[1] / "config.yaml")), \
                         patch("main.OUTPUT_FILE", str(output)):
                        await main.main()
                finally:
                    os.chdir(old_cwd)

            asyncio.run(run_test())
            self.assertEqual(output.read_text(encoding="utf-8"), "existing-subscription")

if __name__ == '__main__':
    unittest.main()
