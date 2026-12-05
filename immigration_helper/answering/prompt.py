"""Loading the agent's instructions, and its search tool and reply format (which the code depends on)."""
import re
from pathlib import Path

from immigration_helper.answering.answer import ReplyKind
from immigration_helper.chat_model import ToolSpec
from immigration_helper.models import Chunk
from immigration_helper.retrieval.rewriting import QUERY_EXAMPLES

_COMMENT = re.compile(r"<!--.*?-->", re.DOTALL)
_QUERY_EXAMPLES_SLOT = "{{query_examples}}"


def load_agent_instructions(path: Path) -> str:
    """The agent's instructions from their Markdown file (prompts/clearpath-agent.md), without the <!-- comments -->
    and with the search examples filled in."""
    text = _COMMENT.sub("", path.read_text(encoding="utf-8")).strip()
    if not text:
        raise ValueError(f"The agent instructions in {path} are empty")
    return text.replace(_QUERY_EXAMPLES_SLOT, QUERY_EXAMPLES)

REPLY_SCHEMA = {
    "type": "object",
    "properties": {
        "reply_type": {"type": "string", "enum": [kind.value for kind in ReplyKind]},
        "answer": {"type": "string", "description": "The reply shown to the person."},
        "cited_chunk_ids": {
            "type": "array",
            "items": {"type": "string"},
            "description": "IDs of the passages the answer is based on; empty for conversation replies.",
        },
    },
    "required": ["reply_type", "answer", "cited_chunk_ids"],
    "additionalProperties": False,
}

SEARCH_TOOL = ToolSpec(
    name="search_instructions",
    description="Search the official USCIS instructions for Forms I-130, I-131, I-485 and I-765. Returns the most "
                "relevant passages, each with its ID, form, section, edition and page.",
    parameters={
        "type": "object",
        "properties": {
            "query": {"type": "string", "description": "What to look for, in the official USCIS vocabulary."},
        },
        "required": ["query"],
        "additionalProperties": False,
    },
)


def format_passages(passages: list[Chunk]) -> str:
    return "\n\n".join(
        f"[{chunk.id}] {chunk.context_header} (edition {chunk.edition:%m/%d/%y}, page {chunk.page_start})\n{chunk.text}"
        for chunk in passages
    )
