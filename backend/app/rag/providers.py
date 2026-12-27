from abc import ABC, abstractmethod
import json
import re
import urllib.request
from app.core.config import settings

class LLMProvider(ABC):
    name = 'base'
    version = '1'
    @abstractmethod
    def generate(self, system_prompt: str, user_prompt: str) -> str: ...

class MockProvider(LLMProvider):
    name = 'mock-grounded'
    version = '1.0'
    _CITE = re.compile(r'^(\[[^\]]+,\s*p\.\d+,\s*§[^\]]+\])\s*(.*)$')

    def generate(self, system_prompt: str, user_prompt: str) -> str:
        # Deterministic extractive fallback so the app works without an external LLM key.
        if 'Combine these evidence summaries' in user_prompt:
            return user_prompt.split('exactly as written:', 1)[-1].strip()
        evidence = []  # list of [citation, text-lines]
        in_ev = False
        for line in user_prompt.splitlines():
            line = line.strip()
            if line.startswith('EVIDENCE:'):
                in_ev = True
                continue
            if not in_ev:
                continue
            m = self._CITE.match(line)
            if m:
                evidence.append([m.group(1), [m.group(2)]])
            elif evidence and line:
                evidence[-1][1].append(line)
        if not evidence:
            return 'I do not have enough retrieved evidence to answer this question.'
        parts = []
        for citation, lines in evidence[:3]:
            snippet = re.sub(r'\s+', ' ', ' '.join(lines)).strip()
            if len(snippet) > 500:
                snippet = snippet[:500].rsplit(' ', 1)[0] + '…'
            parts.append(f"The retrieved evidence indicates: {snippet} {citation}")
        return ' '.join(parts)

class OpenAICompatibleProvider(LLMProvider):
    name = 'openai-compatible'
    version = '1.0'
    def __init__(self, api_key: str, model: str, base_url: str):
        self.api_key, self.model, self.base_url = api_key, model, base_url.rstrip('/')
    def generate(self, system_prompt: str, user_prompt: str) -> str:
        payload = json.dumps({'model': self.model, 'messages': [
            {'role':'system','content':system_prompt}, {'role':'user','content':user_prompt}
        ], 'temperature': 0.1}).encode()
        req = urllib.request.Request(self.base_url + '/chat/completions', data=payload, headers={
            'Content-Type':'application/json', 'Authorization':f'Bearer {self.api_key}'})
        with urllib.request.urlopen(req, timeout=settings.LLM_TIMEOUT_SECONDS) as resp:
            data = json.loads(resp.read().decode())
        return data['choices'][0]['message']['content']

class ResilientProvider(LLMProvider):
    """Wraps a remote provider; on any failure falls back to the extractive mock so /ask never 500s."""
    def __init__(self, primary: LLMProvider):
        self.primary, self.fallback = primary, MockProvider()
        self.name, self.version = primary.name, primary.version
    def generate(self, system_prompt: str, user_prompt: str) -> str:
        try:
            return self.primary.generate(system_prompt, user_prompt)
        except Exception:
            import logging
            logging.getLogger(__name__).exception("LLM provider call failed; using extractive fallback")
            self.name, self.version = self.fallback.name, self.fallback.version
            return self.fallback.generate(system_prompt, user_prompt)

_PLACEHOLDER_KEYS = {'', 'your-provider-api-key', 'changeme', 'change-me'}

def llm_enabled() -> bool:
    return settings.LLM_PROVIDER == 'openai-compatible' and settings.LLM_API_KEY.strip().lower() not in _PLACEHOLDER_KEYS

def get_provider() -> LLMProvider:
    if llm_enabled():
        return ResilientProvider(OpenAICompatibleProvider(settings.LLM_API_KEY, settings.LLM_MODEL, settings.LLM_BASE_URL))
    return MockProvider()
