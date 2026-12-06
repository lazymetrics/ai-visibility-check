"""ai-visibility-check: does ChatGPT, Claude, Perplexity or Grok (xAI API) name your brand?

Public API::

    from ai_visibility_check import VisibilityChecker, CheckConfig, generate_queries

    report = VisibilityChecker(brand="Acme", category="CRM").run()  # uses env keys
    report.mention_rates   # {"openai": 0.4, ...}
    report.to_json(); report.to_markdown()
"""

from .errors import EngineError, NoEnginesError, VisibilityError
from .models import Citation, QueryResult
from .queries import derive_category, generate_queries
from .report import Report
from .runner import CheckConfig, VisibilityChecker

__version__ = "0.1.0"

__all__ = [
    "CheckConfig",
    "Citation",
    "EngineError",
    "NoEnginesError",
    "QueryResult",
    "Report",
    "VisibilityChecker",
    "VisibilityError",
    "__version__",
    "derive_category",
    "generate_queries",
]
