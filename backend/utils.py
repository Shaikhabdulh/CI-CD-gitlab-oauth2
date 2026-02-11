"""
Utility functions for parsing user agents and extracting metadata
"""
from user_agents import parse
from typing import Dict


def parse_user_agent(user_agent_string: str) -> Dict:
    """Parse user agent string and extract OS, browser, device info"""
    try:
        ua = parse(user_agent_string)
        
        return {
            "browser": f"{ua.browser.family} {ua.browser.version_string}",
            "browser_family": ua.browser.family,
            "browser_version": ua.browser.version_string,
            "os": f"{ua.os.family} {ua.os.version_string}",
            "os_family": ua.os.family,
            "os_version": ua.os.version_string,
            "device": ua.device.family,
            "is_mobile": ua.is_mobile,
            "is_tablet": ua.is_tablet,
            "is_pc": ua.is_pc,
            "is_bot": ua.is_bot,
            "raw": user_agent_string[:100]  # Store first 100 chars
        }
    except Exception as e:
        print(f"⚠️ User-Agent parsing failed: {e}")
        return {
            "browser": "Unknown",
            "browser_family": "Unknown",
            "browser_version": "",
            "os": "Unknown",
            "os_family": "Unknown",
            "os_version": "",
            "device": "Unknown",
            "is_mobile": False,
            "is_tablet": False,
            "is_pc": True,
            "is_bot": False,
            "raw": user_agent_string[:100] if user_agent_string else ""
        }


def get_device_icon(ua_data: Dict) -> str:
    """Get emoji icon based on device type"""
    if ua_data.get("is_bot"):
        return "🤖"
    elif ua_data.get("is_mobile"):
        return "📱"
    elif ua_data.get("is_tablet"):
        return "📱"
    else:
        return "💻"


def get_os_icon(os_family: str) -> str:
    """Get emoji icon for OS"""
    os_lower = os_family.lower()
    
    if "windows" in os_lower:
        return "🪟"
    elif "mac" in os_lower or "ios" in os_lower:
        return "🍎"
    elif "linux" in os_lower:
        return "🐧"
    elif "android" in os_lower:
        return "🤖"
    else:
        return "💻"


def get_browser_icon(browser_family: str) -> str:
    """Get emoji icon for browser"""
    browser_lower = browser_family.lower()
    
    if "chrome" in browser_lower:
        return "🌐"
    elif "firefox" in browser_lower:
        return "🦊"
    elif "safari" in browser_lower:
        return "🧭"
    elif "edge" in browser_lower:
        return "🌊"
    else:
        return "🌐"
