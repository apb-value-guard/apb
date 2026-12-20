"""Glossary on /method, and links to it from the first use of each acronym on every page."""
import re
from html import escape

# (slug, term as shown, pattern that finds it in text, meaning)
TERMS = [
    ("aml", "AML", r"AML", "Anti-money laundering: the checks that look for criminal money."),
    ("apb", "APB", r"APB", "Agent Payments Benchmark: this project. APB World tests, APB Guard controls, Decision Receipts prove."),
    ("api", "API", r"APIs?", "Application programming interface: how one system calls another."),
    ("currency", "USD, MXN, INR, KES", r"USD|MXN|INR|KES", "Currency codes: US dollar, Mexican peso, Indian rupee, Kenyan shilling."),
    ("dma", "DMA", r"DMA", "Digital Markets Act: EU rules for the largest online platforms."),
    ("dora", "DORA", r"DORA", "Digital Operational Resilience Act: EU rules on technology risk in finance."),
    ("dvs", "DVS", r"DVS", "Delivered Value Score: what the recipient gets on the chosen route, as a share of the best eligible route."),
    ("fapi", "FAPI", r"FAPI", "An OpenID security profile for high-value APIs such as banking."),
    ("gdpr", "GDPR", r"GDPR", "General Data Protection Regulation: EU privacy law."),
    ("handoff", "HANDOFF", r"HANDOFF", "APB Guard's fourth answer: pass the case to a person or another provider instead of paying."),
    ("iban", "IBAN", r"IBAN", "International Bank Account Number."),
    ("ict", "ICT", r"ICT", "Information and communication technology."),
    ("idp", "IdP", r"IdP", "Identity provider: the service that confirms who a user or agent is."),
    ("iso", "ISO, IEC", r"ISO(?:/IEC)?", "The two international standards bodies that publish joint security and AI management standards."),
    ("json", "JSON", r"JSON", "A common text format for structured data."),
    ("kyc", "KYC", r"KYC", "Know your customer: identity checks on the person sending money."),
    ("mcp", "MCP", r"MCP", "Model Context Protocol: a standard way for AI agents to call tools."),
    ("nda", "NDA", r"NDA", "Non-disclosure agreement."),
    ("nis2", "NIS2", r"NIS2", "EU directive on the security of network and information systems."),
    ("nist", "NIST", r"NIST", "US National Institute of Standards and Technology. Its AI RMF is a risk management framework for AI."),
    ("oauth", "OAuth", r"OAuth", "A standard for giving an app limited access without sharing a password."),
    ("owasp", "OWASP", r"OWASP", "Open Worldwide Application Security Project: publishes security guidance."),
    ("pci-dss", "PCI DSS", r"PCI DSS", "Payment Card Industry Data Security Standard."),
    ("psd2", "PSD2", r"PSD2", "Second Payment Services Directive: EU law on payment services."),
    ("psp", "PSP", r"PSP", "Payment service provider."),
    ("sca", "SCA", r"SCA", "Strong customer authentication: confirming a payment with two independent factors."),
    ("sha-256", "SHA-256", r"SHA-256", "A fingerprint of a file or record. Any change to the content changes the fingerprint."),
    ("sla", "SLA", r"SLA", "Service level agreement: a promised level of service."),
    ("soc2", "SOC 2", r"SOC 2", "System and Organization Controls 2: an independent audit report on a company's security controls."),
    ("spei", "SPEI", r"SPEI", "Mexico's interbank transfer system."),
    ("upi", "UPI", r"UPI", "Unified Payments Interface: India's instant payment system."),
]

_SKIP = {"a", "abbr", "button", "caption", "code", "h1", "h2", "h3", "h4", "label", "option", "pre", "script",
         "select", "style", "summary", "svg", "title"}
_VOID = {"br", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}
_FIND = re.compile("|".join(f"(?P<t{i}>(?<![\\w-])(?:{t[2]})(?![\\w]))" for i, t in enumerate(TERMS)))


def link_first_uses(html, page_url, skip=()):
    """Link the first plain-text use of each term. Headings, links, code and controls are left alone."""
    done, stack, out = set(skip), [], []
    for part in re.split(r"(<!--.*?-->|<script\b.*?</script>|<style\b.*?</style>|<[^>]+>)", html, flags=re.S):
        if part.startswith("<"):
            m = re.match(r"<(/?)([a-zA-Z0-9]+)", part)
            if m and not part.startswith(("<script", "<style")):
                name = m.group(2).lower()
                if m.group(1):
                    name = "a" if name == "dl" and "dl" not in stack and "a" in stack else name
                    if name in stack:
                        while stack.pop() != name:
                            pass
                elif name not in _VOID and not part.endswith("/>"):
                    # the glossary itself never links to itself
                    stack.append("a" if 'glossary"' in part and name == "dl" else name)
        elif not _SKIP.intersection(stack):
            def sub(m):
                slug = TERMS[int(m.lastgroup[1:])][0]
                if slug in done:
                    return m.group(0)
                done.add(slug)
                return f'<a class="gl" href="{page_url}#g-{slug}">{m.group(0)}</a>'
            part = _FIND.sub(sub, part)
        out.append(part)
    return "".join(out)


def glossary():
    rows = "".join(f'<dt id="g-{slug}">{escape(term)}</dt><dd>{escape(text)}</dd>' for slug, term, _, text in TERMS)
    return f'<dl class="kv2 glossary">{rows}</dl>'
