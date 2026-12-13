import json
import re
import subprocess
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
ZH_HANS = ROOT / "host/Resources/zh-Hans.lproj/Localizable.strings"


def load_strings(path: Path) -> dict[str, str]:
    if not path.is_file():
        raise AssertionError(f"missing localization table: {path}")
    result = subprocess.run(
        ["plutil", "-convert", "json", "-o", "-", str(path)],
        check=True,
        capture_output=True,
        text=True,
    )
    return json.loads(result.stdout)


def placeholders(value: str) -> list[str]:
    return sorted(re.findall(r"%(?:\d+\$)?(?:@|lld|ld|d|f)", value))


class HostLocalizationTests(unittest.TestCase):
    def test_simplified_chinese_covers_the_primary_user_flows(self):
        strings = load_strings(ZH_HANS)
        expected = {
            "Apps": "应用",
            "Projects": "项目",
            "Settings": "设置",
            "Build iPhone apps on your iPhone": "在 iPhone 上构建 iPhone 应用",
            "No account, no tracking.": "无需账户，不进行跟踪。",
            "Get the iOS SDK": "获取 iOS SDK",
            "Signing & Runtime": "签名与运行环境",
            "New Project": "新建项目",
            "New with Agent": "使用智能体新建",
            "Build Settings": "构建设置",
            "Run": "运行",
            "Agent": "智能体",
            "Add an API key": "添加 API 密钥",
            "Providers": "服务商",
            "Import Project": "导入项目",
            "Import from GitHub": "从 GitHub 导入",
            "Export": "导出",
            "Cancel": "取消",
            "Done": "完成",
        }
        self.assertEqual({key: strings.get(key) for key in expected}, expected)

    def test_translations_preserve_format_placeholders(self):
        strings = load_strings(ZH_HANS)
        mismatches = {
            key: (placeholders(key), placeholders(value))
            for key, value in strings.items()
            if placeholders(key) != placeholders(value)
        }
        self.assertEqual(mismatches, {})

    def test_project_bundles_the_simplified_chinese_table(self):
        project = (ROOT / "host/project.yml").read_text()
        self.assertIn("Resources/zh-Hans.lproj/Localizable.strings", project)


if __name__ == "__main__":
    unittest.main()
