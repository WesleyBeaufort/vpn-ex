#!/usr/bin/env python3
"""Extracteurs et convertisseurs pour sources alternatives non-Telegram."""
import base64
import json
import re
import urllib.parse

# ==============================================================================
# SOURCES ALTERNATIVES NON-TELEGRAM VÉRIFIÉES
# (name, url, kind)  kind in: sub_raw | clash_yaml | singbox_json | node_blog | social_api
# ==============================================================================
CURATED_ALT_SOURCES = [
    # --- 1. Agrégateurs & APIs Web / Blogs Quotidiens ---
    ("FreeClashNode (Blog)", "https://www.freeclashnode.com/", "node_blog"),
    ("V2rayShare (Blog)", "https://v2rayshare.org/", "node_blog"),
    ("NodeFree (WordPress API)", "https://nodefree.me/wp-json/wp/v2/posts?per_page=3", "node_blog"),
    ("Mibei77 (WordPress API)", "https://www.mibei77.com/wp-json/wp/v2/posts?per_page=3", "node_blog"),
    ("Shadowmere API (Shadowsocks)", "https://shadowmere.xyz/api/b64sub/", "sub_raw"),
    ("ProxyPool Link (Clash)", "https://proxypool.link/clash/proxies", "clash_yaml"),

    # --- 2. Réseaux sociaux alternatifs (APIs publiques sans auth) ---
    ("Mastodon.social #v2ray", "https://mastodon.social/api/v1/timelines/tag/v2ray?limit=40", "social_api"),
    ("Mastodon.social #vless", "https://mastodon.social/api/v1/timelines/tag/vless?limit=40", "social_api"),
    ("Mastodon.social #vmess", "https://mastodon.social/api/v1/timelines/tag/vmess?limit=40", "social_api"),
    ("Mastodon.social #shadowsocks", "https://mastodon.social/api/v1/timelines/tag/shadowsocks?limit=40", "social_api"),
    ("Mastodon.social #vpn", "https://mastodon.social/api/v1/timelines/tag/vpn?limit=40", "social_api"),
    ("Fosstodon.org #v2ray", "https://fosstodon.org/api/v1/timelines/tag/v2ray?limit=40", "social_api"),
    ("Mstdn.social #v2ray", "https://mstdn.social/api/v1/timelines/tag/v2ray?limit=40", "social_api"),
    ("Lemmy.world v2ray", "https://lemmy.world/api/v3/search?q=v2ray&type_=Posts&sort=New&limit=30", "social_api"),
    ("Lemmy.world vless", "https://lemmy.world/api/v3/search?q=vless&type_=Posts&sort=New&limit=30", "social_api"),
    ("Lemmy.world shadowsocks", "https://lemmy.world/api/v3/search?q=shadowsocks&type_=Posts&sort=New&limit=30", "social_api"),

    # --- 3. Convertisseurs Clash YAML & Sing-box JSON ---
    ("0xRadikal Clash YAML", "https://raw.githubusercontent.com/0xRadikal/Free-v2ray-Configs/main/all/clash.yaml", "clash_yaml"),
    ("0xRadikal Sing-box JSON", "https://raw.githubusercontent.com/0xRadikal/Free-v2ray-Configs/main/all/singbox.json", "singbox_json"),
    ("Au1rxx Clash YAML", "https://raw.githubusercontent.com/Au1rxx/free-vpn-subscriptions/main/output/all-verified/clash-0001.yaml", "clash_yaml"),
    ("Au1rxx Sing-box JSON", "https://raw.githubusercontent.com/Au1rxx/free-vpn-subscriptions/main/output/singbox.json", "singbox_json"),
    ("YawStar Sing-box JSON", "https://raw.githubusercontent.com/YawStar/Proxy-Hunter/main/configs/singbox_configs_all.json", "singbox_json"),
    ("Snakem982 ProxyPool Clash", "https://raw.githubusercontent.com/snakem982/proxypool/main/source/clash-meta-2.yaml", "clash_yaml"),
    ("Ovmvo FreeSub Clash", "https://raw.githubusercontent.com/ovmvo/FreeSub/main/sub/raw/01.yaml", "clash_yaml"),
    ("FLAT447 Clash YAML", "https://raw.githubusercontent.com/FLAT447/v2ray-lists/main/sources/output/CLASH/WHITE_LITE.yaml", "clash_yaml"),
    ("Hamedcode Clash YAML", "https://raw.githubusercontent.com/hamedcode/port-based-v2ray-configs/main/sub/clash.yaml", "clash_yaml"),
    ("Igareck Russia Clash YAML", "https://raw.githubusercontent.com/igareck/vpn-configs-for-russia/main/Export/Clash/RU_DIRECT/BLACK_SS%2BAll_RUS_clash_rudirect.yaml", "clash_yaml"),
    ("Lanzm MetaFetch Clash", "https://raw.githubusercontent.com/lanzm/MetaFetch/master/list.meta.yml", "clash_yaml"),
    ("Mahdibland Eternity Clash", "https://raw.githubusercontent.com/mahdibland/ShadowsocksAggregator/master/Eternity.yml", "clash_yaml"),
    ("R3ZARAHIMI Clash YAML", "https://raw.githubusercontent.com/R3ZARAHIMI/tg-v2ray-configs-every2h/main/Config-jo.yaml", "clash_yaml"),
    ("Shayanthn Clash YAML", "https://raw.githubusercontent.com/Shayanthn/V2ray-Tester-Pro/main/subscriptions/clash.yaml", "clash_yaml"),
    ("V2raynnodes Clash YAML", "https://raw.githubusercontent.com/v2raynnodes/v2rayfree/main/nodes/blues.yaml", "clash_yaml"),
    ("Cbusifabcap Mihomo Clash", "https://raw.githubusercontent.com/cbusifabcap/daily_free_vpn/main/sub/mihomo.yml", "clash_yaml"),

    # --- 4. Dépôts GitHub / CDN Raw Subscriptions ---
    ("0xRadikal All Configs", "https://raw.githubusercontent.com/0xRadikal/Free-v2ray-Configs/main/all/configs.txt", "sub_raw"),
    ("10Dream Sub-Mod", "https://raw.githubusercontent.com/10Dream/sub-mod/main/sub/normal/10ium-V2Hub3-merged", "sub_raw"),
    ("10ium ScrapeAndCategorize", "https://raw.githubusercontent.com/10ium/ScrapeAndCategorize/refs/heads/main/output_configs/ShadowSocks.txt", "sub_raw"),
    ("10ium V2Hub3", "https://raw.githubusercontent.com/10ium/V2Hub3/main/merged_base64", "sub_raw"),
    ("10ium Hysteria2", "https://raw.githubusercontent.com/10ium/V2ray-Config/main/Splitted-By-Protocol/hysteria2.txt", "sub_raw"),
    ("10ium Mixed Iran", "https://raw.githubusercontent.com/10ium/base64-encoder/main/encoded/10ium_mixed_iran.txt", "sub_raw"),
    ("10ium Free Config", "https://raw.githubusercontent.com/10ium/free-config/refs/heads/main/HighSpeed.txt", "sub_raw"),
    ("4n0nymou3 Proxy Fetcher", "https://raw.githubusercontent.com/4n0nymou3/multi-proxy-config-fetcher/refs/heads/main/configs/proxy_configs.txt", "sub_raw"),
    ("ALIILAPRO v2rayNG", "https://raw.githubusercontent.com/ALIILAPRO/v2rayNG-Config/main/sub.txt", "sub_raw"),
    ("Alirewa V2ray Configs", "https://raw.githubusercontent.com/Alirewa/V2ray-Configs/main/config.txt", "sub_raw"),
    ("AmirrezaFarnamTaheri HUNTX", "https://raw.githubusercontent.com/AmirrezaFarnamTaheri/HUNTX/main/outputs/all_sources.json", "sub_raw"),
    ("Argh94 V2RayAutoConfig", "https://raw.githubusercontent.com/Argh94/V2RayAutoConfig/refs/heads/main/configs/ShadowSocks.txt", "sub_raw"),
    ("Au1rxx Base64 Sub", "https://raw.githubusercontent.com/Au1rxx/free-vpn-subscriptions/main/output/v2ray-base64.txt", "sub_raw"),
    ("AzadNetCH", "https://raw.githubusercontent.com/AzadNetCH/Clash/main/AzadNet.txt", "sub_raw"),
    ("ByeWhiteLists2", "https://raw.githubusercontent.com/ByeWhiteLists/ByeWhiteLists2/refs/heads/main/ByeWhiteLists2.txt", "sub_raw"),
    ("CidVpn Config", "https://raw.githubusercontent.com/CidVpn/cid-vpn-config/refs/heads/main/general.txt", "sub_raw"),
    ("Eag1e_YT Sub", "https://raw.githubusercontent.com/Created-By/Telegram-Eag1e_YT/refs/heads/main/%40Eag1e_YT", "sub_raw"),
    ("Danialsamadi v2go", "https://raw.githubusercontent.com/Danialsamadi/v2go/refs/heads/main/AllConfigsSub.txt", "sub_raw"),
    ("DarknessShade V2mix", "https://raw.githubusercontent.com/DarknessShade/Sub/main/V2mix", "sub_raw"),
    ("DiDiten HiN-VPN", "https://raw.githubusercontent.com/DiDiten/HiN-VPN/refs/heads/main/subscription/hiddify/mix", "sub_raw"),
    ("DiDiten Proxy Fetcher", "https://raw.githubusercontent.com/DiDiten/multi-proxy-config-fetcher/refs/heads/main/configs/proxy_configs.txt", "sub_raw"),
    ("Diversan313 Apex Parser", "https://raw.githubusercontent.com/Diversan313/apex-parser/main/subs/main/alive_full.txt", "sub_raw"),
    ("F0rc3Run Proxies", "https://raw.githubusercontent.com/F0rc3Run/F0rc3Run/refs/heads/main/Best-Results/proxies.txt", "sub_raw"),
    ("FLAT447 White Full", "https://raw.githubusercontent.com/FLAT447/v2ray-lists/main/sources/output/WHITE_FULL.txt", "sub_raw"),
    ("Farid-Karimi Collector", "https://raw.githubusercontent.com/Farid-Karimi/Config-Collector/refs/heads/main/mixed_iran.txt", "sub_raw"),
    ("Freedom-Finder All", "https://raw.githubusercontent.com/Freedom-Guard-Builder/Freedom-Finder/main/out/configs/all.txt", "sub_raw"),
    ("HosseinKoofi V2rayCollector", "https://raw.githubusercontent.com/HosseinKoofi/GO_V2rayCollector/main/vless_iran.txt", "sub_raw"),
    ("Kolandone Vless", "https://raw.githubusercontent.com/Kolandone/v2raycollector/refs/heads/main/vless.txt", "sub_raw"),
    ("Leon406 SubCrawler", "https://raw.githubusercontent.com/Leon406/SubCrawler/master/sub/share/vless", "sub_raw"),
    ("MahanKenway Freedom-V2Ray", "https://raw.githubusercontent.com/MahanKenway/Freedom-V2Ray/main/configs/mix_sub.txt", "sub_raw"),
    ("MahanKenway Pusheen-V2Ray", "https://raw.githubusercontent.com/MahanKenway/Pusheen-V2Ray/main/configs/mix_sub.txt", "sub_raw"),
    ("Mahdi0024 ProxyCollector", "https://raw.githubusercontent.com/Mahdi0024/ProxyCollector/master/sub/proxies.txt", "sub_raw"),
    ("MatinGhanbari v2ray-configs", "https://raw.githubusercontent.com/MatinGhanbari/v2ray-configs/main/subscriptions/base64/all_sub.txt", "sub_raw"),
    ("Mehinator Derafsh", "https://raw.githubusercontent.com/Mehinator/Derafsh/main/derafsh_sub.txt", "sub_raw"),
    ("MhdiTaheri V2rayCollector_Py", "https://raw.githubusercontent.com/MhdiTaheri/V2rayCollector_Py/refs/heads/main/sub/Mix/mix.txt", "sub_raw"),
    ("MohammadBahemmat Collector", "https://raw.githubusercontent.com/MohammadBahemmat/V2ray-Collector/main/all_servers.txt", "sub_raw"),
    ("Morpheusadam All", "https://raw.githubusercontent.com/morpheusadam/v2ray-config/main/subs/bundles/all.txt", "sub_raw"),
    ("Mosifree Reality", "https://raw.githubusercontent.com/Mosifree/-FREE2CONFIG/refs/heads/main/Reality", "sub_raw"),
    ("MrTelepathic v2ray-sub", "https://raw.githubusercontent.com/MrTelepathic/v2ray-sub/refs/heads/main/configs.txt", "sub_raw"),
    ("NiREvil SSTime", "https://raw.githubusercontent.com/NiREvil/vless/refs/heads/main/sub/SSTime", "sub_raw"),
    ("Pawdroid Free-servers", "https://raw.githubusercontent.com/Pawdroid/Free-servers/main/static/sub_en", "sub_raw"),
    ("ProblemTheCode SylphNet", "https://raw.githubusercontent.com/ProblemTheCode/SylphNet-public/main/sub/sub_plain.txt", "sub_raw"),
    ("Proxydaemitelegram", "https://raw.githubusercontent.com/Proxydaemitelegram/Proxydaemi44/refs/heads/main/Proxydaemi44", "sub_raw"),
    ("R3ZARAHIMI Week History", "https://raw.githubusercontent.com/R3ZARAHIMI/tg-v2ray-configs-every2h/main/conf-week-history.json", "sub_raw"),
    ("Rayan-Config C-Sub", "https://raw.githubusercontent.com/Rayan-Config/C-Sub/refs/heads/main/configs/proxy.txt", "sub_raw"),
    ("ShatakVPN ConfigForge", "https://raw.githubusercontent.com/ShatakVPN/ConfigForge-V2Ray/main/configs/lt/all.txt", "sub_raw"),
    ("Shayanthn Working Configs", "https://raw.githubusercontent.com/Shayanthn/V2ray-Tester-Pro/main/working_configs.json", "sub_raw"),
    ("SoliSpirit SolVPN", "https://raw.githubusercontent.com/SoliSpirit/SolVPN/main/Protocols/vless.txt", "sub_raw"),
    ("SoliSpirit v2ray-configs", "https://raw.githubusercontent.com/SoliSpirit/v2ray-configs/refs/heads/main/all_configs.txt", "sub_raw"),
    ("Stinsonysm GO_V2rayCollector", "https://raw.githubusercontent.com/Stinsonysm/GO_V2rayCollector/refs/heads/main/mixed_iran.txt", "sub_raw"),
    ("Surfboardv2ray TGParse", "https://raw.githubusercontent.com/Surfboardv2ray/TGParse/main/archives/latest_backup/mixed", "sub_raw"),
    ("TelegaVPN free-vpn-keys", "https://raw.githubusercontent.com/TelegaVPN/free-vpn-keys/main/sub/v2raytun/all.txt", "sub_raw"),
    ("V2RayRoot V2RayConfig", "https://raw.githubusercontent.com/V2RayRoot/V2RayConfig/refs/heads/main/Config/vless.txt", "sub_raw"),
    ("Acymz AutoVPN", "https://raw.githubusercontent.com/acymz/AutoVPN/refs/heads/main/data/V2.txt", "sub_raw"),
    ("Aqayerez MatnOfficial", "https://raw.githubusercontent.com/aqayerez/MatnOfficial-VPN/refs/heads/main/MatnOfficial", "sub_raw"),
    ("Arshiacomplus v2rayExtractor", "https://raw.githubusercontent.com/arshiacomplus/v2rayExtractor/refs/heads/main/mix/sub.html", "sub_raw"),
    ("Aviamastersgh Russia", "https://raw.githubusercontent.com/aviamastersgh/vpn-free-russia/main/all_configs.txt", "sub_raw"),
    ("Awesome-vpn", "https://raw.githubusercontent.com/awesome-vpn/awesome-vpn/master/all", "sub_raw"),
    ("Barry-far V2ray-Config", "https://raw.githubusercontent.com/barry-far/V2ray-Config/main/All_Configs_Sub.txt", "sub_raw"),
    ("NoMoreWalls jsDelivr", "https://cdn.jsdelivr.net/gh/peasoft/NoMoreWalls@master/list.txt", "sub_raw"),
    ("Eliv2-ray ELENA", "https://raw.githubusercontent.com/eliv2-ray/ELENA-config/refs/heads/main/Shadow-ELiV2ray", "sub_raw"),
    ("Ermaozi get_subscribe", "https://raw.githubusercontent.com/ermaozi/get_subscribe/main/subscribe/v2ray.txt", "sub_raw"),
    ("Free-nodes v2rayfree", "https://raw.githubusercontent.com/free-nodes/v2rayfree/main/sub", "sub_raw"),
    ("Hamedcode Port-based", "https://raw.githubusercontent.com/hamedcode/port-based-v2ray-configs/main/sub/vless.txt", "sub_raw"),
    ("Hans-thomas v2ray-sub", "https://raw.githubusercontent.com/hans-thomas/v2ray-subscription/refs/heads/master/servers.txt", "sub_raw"),
    ("Iboxz Collector", "https://raw.githubusercontent.com/iboxz/free-v2ray-collector/main/main/mix", "sub_raw"),
    ("Igareck Russia Black", "https://raw.githubusercontent.com/igareck/vpn-configs-for-russia/refs/heads/main/BLACK_SS+All_RUS.txt", "sub_raw"),
    ("Itsyebekhe PSG", "https://raw.githubusercontent.com/itsyebekhe/PSG/main/config.txt", "sub_raw"),
    ("Kasesm Free-Config", "https://raw.githubusercontent.com/kasesm/Free-Config/main/all_raw.txt", "sub_raw"),
    ("Kort0881 Russia VLESS", "https://raw.githubusercontent.com/kort0881/vpn-vless-configs-russia/main/output/vless.txt", "sub_raw"),
    ("Lanzm MetaFetch", "https://raw.githubusercontent.com/lanzm/MetaFetch/master/list.b64", "sub_raw"),
    ("Liketolivefree Kobabi", "https://raw.githubusercontent.com/liketolivefree/kobabi/main/sub_all.txt", "sub_raw"),
    ("Luxxuria Harvester", "https://raw.githubusercontent.com/luxxuria/harvester/main/ping_tested.txt", "sub_raw"),
    ("Mahdibland ShadowsocksAgg", "https://raw.githubusercontent.com/mahdibland/ShadowsocksAggregator/master/sub/splitted/trojan.txt", "sub_raw"),
    ("Mahdibland V2RayAggregator", "https://raw.githubusercontent.com/mahdibland/V2RayAggregator/master/sub/sub_merge.txt", "sub_raw"),
    ("Mehran1404 Sub_Link", "https://raw.githubusercontent.com/mehran1404/Sub_Link/refs/heads/main/V2RAY-Sub.txt", "sub_raw"),
    ("Mermeroo Loon", "https://raw.githubusercontent.com/mermeroo/Loon/refs/heads/main/all.nodes.txt", "sub_raw"),
    ("Mfuu FreeProxies", "https://raw.githubusercontent.com/mfuu/FreeProxies/master/sub", "sub_raw"),
    ("Mheidari98 .proxy", "https://raw.githubusercontent.com/mheidari98/.proxy/main/all", "sub_raw"),
    ("Miladtahanian CFGDumper", "https://raw.githubusercontent.com/miladtahanian/V2RayCFGDumper/main/sub.txt", "sub_raw"),
    ("Mohamadfg-dev Vless", "https://raw.githubusercontent.com/mohamadfg-dev/telegram-v2ray-configs-collector/main/category/vless.txt", "sub_raw"),
    ("Moneyfly1 collectSub", "https://raw.githubusercontent.com/moneyfly1/collectSub/refs/heads/main/config_all_merged_nodes.txt", "sub_raw"),
    ("Ndsphonemy proxy-sub", "https://raw.githubusercontent.com/ndsphonemy/proxy-sub/refs/heads/main/speed.txt", "sub_raw"),
    ("Noahclanman free-xray-gcp", "https://raw.githubusercontent.com/noahclanman/free-xray-gcp/main/output/all/configs.txt", "sub_raw"),
    ("Pie-with-jam PulseProxy", "https://raw.githubusercontent.com/pie-with-jam/PulseProxy/main/githubmirror/21.txt", "sub_raw"),
    ("Pie-with-jam Reborn", "https://raw.githubusercontent.com/pie-with-jam/5ubscrpt10n-Reborn/main/protocols/vl.txt", "sub_raw"),
    ("Rango-cfs NewCollector", "https://raw.githubusercontent.com/rango-cfs/NewCollector/refs/heads/main/v2ray_links.txt", "sub_raw"),
    ("Rasool083 v2ray-sub", "https://raw.githubusercontent.com/rasool083/v2ray-sub/refs/heads/main/sub.txt", "sub_raw"),
    ("Rekt0ro ProxyRift", "https://raw.githubusercontent.com/rekt0ro/ProxyRift/main/subscriptions/all.txt", "sub_raw"),
    ("Ripaojiedian freenode", "https://raw.githubusercontent.com/ripaojiedian/freenode/main/sub", "sub_raw"),
    ("Roosterkid openproxylist", "https://raw.githubusercontent.com/roosterkid/openproxylist/main/V2RAY.txt", "sub_raw"),
    ("Sakha1370 OpenRay", "https://raw.githubusercontent.com/sakha1370/OpenRay/refs/heads/main/output/all_valid_proxies.txt", "sub_raw"),
    ("Svinakraft FlareFeed", "https://raw.githubusercontent.com/svinakraft-maker/FlareFeed/main/public/podpiska.txt", "sub_raw"),
    ("Teknovpnhub", "https://raw.githubusercontent.com/teknovpnhub/v2ray-subscription/refs/heads/main/servers.txt", "sub_raw"),
    ("V2raynnodes blues", "https://raw.githubusercontent.com/v2raynnodes/v2rayfree/main/nodes/blues.txt", "sub_raw"),
    ("Whoahaow rjsxrd", "https://raw.githubusercontent.com/whoahaow/rjsxrd/main/githubmirror/bypass/bypass-all.txt", "sub_raw"),
    ("Wuqb2i4f xray-toolkit", "https://raw.githubusercontent.com/wuqb2i4f/xray-config-toolkit/main/output/base64/mix-uri", "sub_raw"),
    ("Yitong2333 proxy-minging", "https://raw.githubusercontent.com/yitong2333/proxy-minging/refs/heads/main/v2ray.txt", "sub_raw"),
    ("Youfoundamin V2rayCollector", "https://raw.githubusercontent.com/youfoundamin/V2rayCollector/main/vless_iran.txt", "sub_raw"),
    ("LalatinaHub Mineral", "https://raw.githubusercontent.com/LalatinaHub/Mineral/master/result/nodes", "sub_raw"),
    ("Chengaopan AutoMerge", "https://raw.githubusercontent.com/chengaopan/AutoMergePublicNodes/master/list_raw.txt", "sub_raw"),
    ("Ts-sf Fly", "https://raw.githubusercontent.com/ts-sf/fly/main/v2", "sub_raw"),
    ("ZywChannel Free", "https://raw.githubusercontent.com/ZywChannel/free/main/sub", "sub_raw"),
    ("Wrfree", "https://raw.githubusercontent.com/wrfree/free/main/v2", "sub_raw"),
]


# ==============================================================================
# CONVERTISSEUR UNIFIÉ VERS URI STANDARD (CLASH YAML & SING-BOX JSON)
# ==============================================================================
def _b64_encode(text: str) -> str:
    return base64.b64encode(text.encode("utf-8")).decode("ascii")


def _fmt_host(host: str) -> str:
    h = str(host or "").strip()
    if ":" in h and not h.startswith("["):
        return f"[{h}]"
    return h


def _common_to_uri(p: dict) -> str | None:
    ptype = str(p.get("type", "")).lower()
    server = str(p.get("server", "")).strip()
    port = p.get("port")
    if not server or not port:
        return None
    try:
        port_int = int(port)
        if not (1 <= port_int <= 65535):
            return None
    except Exception:
        return None

    host_fmt = _fmt_host(server)
    name = str(p.get("name") or f"{ptype}_{server}").strip()
    frag = urllib.parse.quote(name, safe="")

    if ptype in ("ss", "shadowsocks"):
        method = str(p.get("cipher", "")).strip()
        password = str(p.get("password", "")).strip()
        if not method or not password:
            return None
        cred = _b64_encode(f"{method}:{password}")
        return f"ss://{cred}@{host_fmt}:{port_int}#{frag}"

    if ptype == "vmess":
        uuid = str(p.get("uuid", "")).strip()
        if not uuid:
            return None
        v2 = {
            "v": "2",
            "ps": name,
            "add": server,
            "port": str(port_int),
            "id": uuid,
            "aid": str(p.get("alterId", 0)),
            "scy": str(p.get("cipher") or "auto"),
            "net": str(p.get("network") or "tcp"),
            "type": "none",
            "host": str(p.get("host") or ""),
            "path": str(p.get("path") or ""),
            "tls": "tls" if p.get("tls") else "",
            "sni": str(p.get("sni") or ""),
        }
        return "vmess://" + _b64_encode(json.dumps(v2, separators=(",", ":"), ensure_ascii=False))

    if ptype == "vless":
        uuid = str(p.get("uuid", "")).strip()
        if not uuid:
            return None
        params = {"encryption": "none", "type": str(p.get("network") or "tcp")}
        if p.get("pbk"):
            params["security"] = "reality"
            params["pbk"] = str(p["pbk"])
            if p.get("sid"):
                params["sid"] = str(p["sid"])
        elif p.get("tls"):
            params["security"] = "tls"
        else:
            params["security"] = "none"
        for k in ("sni", "fp", "flow", "host", "path", "serviceName"):
            if p.get(k):
                params[k] = str(p[k])
        qs = urllib.parse.urlencode(params)
        return f"vless://{urllib.parse.quote(uuid, safe='')}@{host_fmt}:{port_int}?{qs}#{frag}"

    if ptype == "trojan":
        password = str(p.get("password", "")).strip()
        if not password:
            return None
        params = {"security": "tls", "type": str(p.get("network") or "tcp")}
        for k in ("sni", "fp", "host", "path", "serviceName"):
            if p.get(k):
                params[k] = str(p[k])
        if p.get("insecure"):
            params["allowInsecure"] = "1"
        qs = urllib.parse.urlencode(params)
        return f"trojan://{urllib.parse.quote(password, safe='')}@{host_fmt}:{port_int}?{qs}#{frag}"

    if ptype in ("hysteria2", "hy2"):
        password = str(p.get("password", "")).strip()
        if not password:
            return None
        params = {}
        if p.get("sni"):
            params["sni"] = str(p["sni"])
        if p.get("insecure"):
            params["insecure"] = "1"
        if p.get("obfs"):
            params["obfs"] = str(p["obfs"])
        if p.get("obfs_password"):
            params["obfs-password"] = str(p["obfs_password"])
        qs = urllib.parse.urlencode(params)
        return f"hy2://{urllib.parse.quote(password, safe='')}@{host_fmt}:{port_int}" + (f"?{qs}" if qs else "") + f"#{frag}"

    if ptype == "tuic":
        uuid = str(p.get("uuid", "")).strip()
        password = str(p.get("password", "")).strip()
        if not uuid:
            return None
        params = {}
        if p.get("sni"):
            params["sni"] = str(p["sni"])
        if p.get("cc"):
            params["congestion_control"] = str(p["cc"])
        if p.get("udp_mode"):
            params["udp_relay_mode"] = str(p["udp_mode"])
        qs = urllib.parse.urlencode(params)
        auth = f"{urllib.parse.quote(uuid, safe='')}:{urllib.parse.quote(password, safe='')}"
        return f"tuic://{auth}@{host_fmt}:{port_int}" + (f"?{qs}" if qs else "") + f"#{frag}"

    return None


def _parse_yaml_scalar(val: str):
    v = val.strip()
    if not v:
        return ""
    if (v.startswith('"') and v.endswith('"')) or (v.startswith("'") and v.endswith("'")):
        return v[1:-1]
    low = v.lower()
    if low == "true":
        return True
    if low == "false":
        return False
    if low in ("null", "~"):
        return None
    if re.fullmatch(r"-?\d+", v):
        try:
            return int(v)
        except Exception:
            return v
    return v


def _parse_flow_dict(s: str) -> dict | None:
    """Parse un objet Clash flow-style '{name: x, type: vless, ws-opts: {path: /, headers: {Host: y}}}'."""
    s = s.strip()
    if not (s.startswith("{") and s.endswith("}")):
        return None
    # Essai JSON rapide d'abord
    try:
        obj = json.loads(s)
        if isinstance(obj, dict):
            return obj
    except Exception:
        pass

    inner = s[1:-1]
    res = {}
    i, n = 0, len(inner)
    while i < n:
        while i < n and inner[i] in " ,\t\r\n":
            i += 1
        if i >= n:
            break
        # Lire la clé jusqu'à ':'
        k_start = i
        quote_ch = None
        while i < n:
            ch = inner[i]
            if quote_ch:
                if ch == quote_ch and inner[i - 1] != "\\":
                    quote_ch = None
            elif ch in ("'", '"'):
                quote_ch = ch
            elif ch == ":":
                break
            i += 1
        if i >= n:
            break
        key = str(_parse_yaml_scalar(inner[k_start:i])).strip()
        i += 1
        while i < n and inner[i] in " \t":
            i += 1
        if i >= n:
            break

        # Lire la valeur (scalaire, {...} ou [...])
        v_start = i
        if inner[i] in "{[":
            stack = [inner[i]]
            i += 1
            q = None
            while i < n and stack:
                ch = inner[i]
                if q:
                    if ch == q and inner[i - 1] != "\\":
                        q = None
                else:
                    if ch in ("'", '"'):
                        q = ch
                    elif ch in "{[":
                        stack.append(ch)
                    elif ch == "}" and stack[-1] == "{":
                        stack.pop()
                    elif ch == "]" and stack[-1] == "[":
                        stack.pop()
                i += 1
            raw_val = inner[v_start:i].strip()
            if raw_val.startswith("{"):
                res[key] = _parse_flow_dict(raw_val) or {}
            else:
                res[key] = raw_val
        else:
            q = None
            while i < n:
                ch = inner[i]
                if q:
                    if ch == q and inner[i - 1] != "\\":
                        q = None
                else:
                    if ch in ("'", '"'):
                        q = ch
                    elif ch == ",":
                        break
                i += 1
            res[key] = _parse_yaml_scalar(inner[v_start:i])
    return res


def _clash_to_common(d: dict) -> dict:
    ws = d.get("ws-opts") if isinstance(d.get("ws-opts"), dict) else {}
    ws_headers = ws.get("headers") if isinstance(ws.get("headers"), dict) else {}
    grpc = d.get("grpc-opts") if isinstance(d.get("grpc-opts"), dict) else {}
    reality = d.get("reality-opts") if isinstance(d.get("reality-opts"), dict) else {}
    return {
        "name": d.get("name"),
        "type": d.get("type"),
        "server": d.get("server"),
        "port": d.get("port"),
        "uuid": d.get("uuid"),
        "cipher": d.get("cipher"),
        "password": d.get("password"),
        "alterId": d.get("alterId", 0),
        "tls": bool(d.get("tls")),
        "sni": d.get("servername") or d.get("sni") or "",
        "fp": d.get("client-fingerprint") or "",
        "flow": d.get("flow") or "",
        "network": d.get("network") or "tcp",
        "path": ws.get("path") or "",
        "host": ws_headers.get("Host") or ws_headers.get("host") or "",
        "serviceName": grpc.get("grpc-service-name") or "",
        "pbk": reality.get("public-key") or "",
        "sid": reality.get("short-id") or "",
        "insecure": bool(d.get("skip-cert-verify")),
        "obfs": d.get("obfs") or "",
        "obfs_password": d.get("obfs-password") or "",
        "cc": d.get("congestion-controller") or "",
        "udp_mode": d.get("udp-relay-mode") or "",
    }


def extract_from_clash_yaml(text: str) -> list[str]:
    """Extrait et convertit les proxys d'un fichier Clash / Mihomo YAML en URIs standard."""
    uris = []
    lines = text.splitlines()
    in_proxies = False
    current_block: dict | None = None
    sub_stack: list[tuple[int, dict]] = []

    def flush_block():
        nonlocal current_block
        if current_block:
            uri = _common_to_uri(_clash_to_common(current_block))
            if uri:
                uris.append(uri)
            current_block = None

    for raw_line in lines:
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        indent = len(raw_line) - len(raw_line.lstrip(" "))

        if indent == 0 and not stripped.startswith("-"):
            key_only = stripped.split(":", 1)[0].strip()
            if key_only == "proxies":
                in_proxies = True
                continue
            if in_proxies:
                flush_block()
                break
            continue

        if not in_proxies:
            continue

        if stripped.startswith("- "):
            flush_block()
            after = stripped[2:].strip()
            if after.startswith("{") and after.endswith("}"):
                parsed = _parse_flow_dict(after)
                if parsed:
                    uri = _common_to_uri(_clash_to_common(parsed))
                    if uri:
                        uris.append(uri)
                continue
            current_block = {}
            sub_stack = [(indent + 2, current_block)]
            if ":" in after:
                k, v = after.split(":", 1)
                current_block[k.strip()] = _parse_yaml_scalar(v)
        elif current_block is not None and ":" in stripped:
            while len(sub_stack) > 1 and indent < sub_stack[-1][0]:
                sub_stack.pop()
            target = sub_stack[-1][1]
            k, v = stripped.split(":", 1)
            k = k.strip()
            v_str = v.strip()
            if not v_str:
                nested = {}
                target[k] = nested
                sub_stack.append((indent + 2, nested))
            elif v_str.startswith("{") and v_str.endswith("}"):
                target[k] = _parse_flow_dict(v_str) or {}
            else:
                target[k] = _parse_yaml_scalar(v_str)

    flush_block()
    return uris


def extract_from_singbox_json(text: str) -> list[str]:
    """Extrait et convertit les outbounds d'une config sing-box JSON en URIs standard."""
    try:
        data = json.loads(text)
    except Exception:
        return []
    outbounds = data.get("outbounds") if isinstance(data, dict) else (data if isinstance(data, list) else [])
    if not isinstance(outbounds, list):
        return []

    uris = []
    for ob in outbounds:
        if not isinstance(ob, dict):
            continue
        otype = str(ob.get("type", "")).lower()
        if otype not in ("vless", "vmess", "trojan", "shadowsocks", "hysteria2", "tuic"):
            continue
        tls = ob.get("tls") if isinstance(ob.get("tls"), dict) else {}
        utls = tls.get("utls") if isinstance(tls.get("utls"), dict) else {}
        reality = tls.get("reality") if isinstance(tls.get("reality"), dict) else {}
        tr = ob.get("transport") if isinstance(ob.get("transport"), dict) else {}
        tr_headers = tr.get("headers") if isinstance(tr.get("headers"), dict) else {}
        obfs = ob.get("obfs") if isinstance(ob.get("obfs"), dict) else {}

        host_val = tr_headers.get("Host") or tr_headers.get("host") or ""
        if isinstance(host_val, list):
            host_val = host_val[0] if host_val else ""

        common = {
            "name": ob.get("tag") or ob.get("server"),
            "type": otype,
            "server": ob.get("server"),
            "port": ob.get("server_port"),
            "uuid": ob.get("uuid"),
            "cipher": ob.get("method") or ob.get("security"),
            "password": ob.get("password"),
            "alterId": ob.get("alter_id", 0),
            "tls": bool(tls.get("enabled")),
            "sni": tls.get("server_name") or "",
            "fp": utls.get("fingerprint") or "",
            "flow": ob.get("flow") or "",
            "network": tr.get("type") or "tcp",
            "path": tr.get("path") or "",
            "host": host_val,
            "serviceName": tr.get("service_name") or "",
            "pbk": reality.get("public_key") or "",
            "sid": reality.get("short_id") or "",
            "insecure": bool(tls.get("insecure")),
            "obfs": obfs.get("type") or "",
            "obfs_password": obfs.get("password") or "",
            "cc": ob.get("congestion_control") or "",
            "udp_mode": ob.get("udp_relay_mode") or "",
        }
        uri = _common_to_uri(common)
        if uri:
            uris.append(uri)
    return uris
