from typing import TypedDict, Optional

class AgentState(TypedDict):
    task: str
    draft: Optional[str]
    approved: Optional[bool]
    image_path: Optional[str]
    final_output: Optional[str]
    