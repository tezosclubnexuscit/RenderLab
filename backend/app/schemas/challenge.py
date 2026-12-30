from typing import Annotated, List, Optional, Literal
from pydantic import BaseModel, Field
from datetime import datetime


MAX_TESTS = 100
SourceCode = Annotated[str, Field(max_length=256_000)]
HintSourceCode = Annotated[str, Field(max_length=32_000)]
Identifier = Annotated[str, Field(max_length=100)]
TestDescription = Annotated[str, Field(max_length=2_048)]
Prompt = Annotated[str, Field(max_length=8_192)]
Endpoint = Annotated[str, Field(max_length=2_048)]
ModelName = Annotated[str, Field(max_length=255)]
APIKey = Annotated[str, Field(max_length=4_096)]


class StarterCode(BaseModel):
    html: str = ""
    css: str = ""
    javascript: str = ""


class StarterCodeInput(StarterCode):
    html: SourceCode = ""
    css: SourceCode = ""
    javascript: SourceCode = ""


class TestCaseSchema(BaseModel):
    test_id: str
    description: str
    test_type: str = "dom"
    selector: Optional[str] = None
    property_name: Optional[str] = None
    expected_value: Optional[str] = None
    assertion_code: Optional[str] = None
    order_index: int = 0


class TestCaseInput(TestCaseSchema):
    test_id: Identifier
    description: TestDescription
    test_type: Identifier = "dom"
    selector: Optional[TestDescription] = None
    property_name: Optional[TestDescription] = None
    expected_value: Optional[TestDescription] = None
    assertion_code: Optional[Prompt] = None


class ChallengeBase(BaseModel):
    id: str
    title: str
    description: str
    difficulty: str = "easy"
    topics: List[str] = []
    mode: str = "fill_blanks"
    starter_code: StarterCode
    requirements: List[str] = []
    hints: List[str] = []
    estimated_minutes: int = 15
    is_approved: bool = True


class ChallengeCreate(ChallengeBase):
    id: Identifier
    title: Annotated[str, Field(max_length=200)]
    description: Prompt
    difficulty: Identifier = "easy"
    mode: Identifier = "fill_blanks"
    topics: List[Identifier] = Field(default_factory=list, max_length=50)
    requirements: List[TestDescription] = Field(default_factory=list, max_length=50)
    hints: List[TestDescription] = Field(default_factory=list, max_length=50)
    starter_code: StarterCodeInput
    tests: List[TestCaseInput] = Field(max_length=MAX_TESTS)
    solution_code: Optional[StarterCodeInput] = None


class ChallengeResponse(ChallengeBase):
    tests: List[TestCaseSchema]
    solution_code: Optional[StarterCode] = None
    created_at: Optional[datetime] = None


class ChallengeListItem(BaseModel):
    id: str
    title: str
    description: str
    difficulty: str
    topics: List[str]
    mode: str
    estimated_minutes: int
    is_approved: bool
    is_solved: bool = False
    tests_count: int = 0


class SubmissionResultItem(BaseModel):
    test_id: str
    description: str
    passed: bool
    message: Optional[str] = None


class SubmissionResultInput(SubmissionResultItem):
    test_id: Identifier
    description: TestDescription
    message: Optional[Prompt] = None


class SubmissionRequest(BaseModel):
    challenge_id: Identifier
    code_html: SourceCode = ""
    code_css: SourceCode = ""
    code_js: SourceCode = ""
    results_override: Optional[List[SubmissionResultInput]] = Field(default=None, max_length=MAX_TESTS)


class SubmissionResponse(BaseModel):
    attempt_id: str
    challenge_id: str
    status: Literal["passed", "failed", "error"]
    passed_count: int
    total_count: int
    execution_time_ms: float
    results: List[SubmissionResultItem]
    created_at: Optional[datetime] = None


class GenerateChallengeRequest(BaseModel):
    topic: TestDescription = "css flexbox"
    blueprint_id: Optional[Identifier] = None
    category: Optional[Literal["html", "css", "javascript"]] = None
    difficulty: Literal["easy", "medium", "hard"] = "easy"
    mode: Literal["fill_blanks", "fix_broken", "build_component", "recreate_page"] = "fill_blanks"
    learning_objective: Optional[Prompt] = None
    custom_prompt: Optional[Prompt] = None


class LLMConfigBase(BaseModel):
    provider: Literal["ollama", "gemini", "openai", "groq", "anthropic", "custom"] = "ollama"
    base_url: str = "http://localhost:11434"
    model: str = "deepseek-coder:6.7b"
    temperature: float = 0.3


class LLMConfigSchema(LLMConfigBase):
    base_url: Endpoint = "http://localhost:11434"
    model: ModelName = "deepseek-coder:6.7b"
    # Omitted/null preserves an existing key for the same provider/endpoint;
    # an explicit empty string clears it.
    api_key: Optional[APIKey] = None


class LLMConfigResponse(LLMConfigBase):
    has_api_key: bool = False


class TestConnectionRequest(BaseModel):
    provider: Optional[Identifier] = None
    base_url: Optional[Endpoint] = None
    model: Optional[ModelName] = None
    api_key: Optional[APIKey] = None


class AIHintRequest(BaseModel):
    challenge_id: Identifier
    code_html: HintSourceCode = ""
    code_css: HintSourceCode = ""
    code_js: HintSourceCode = ""
    failed_tests: List[TestDescription] = Field(default_factory=list, max_length=MAX_TESTS)
    user_question: Optional[Prompt] = None


class AIHintResponse(BaseModel):
    hint: str
    explanation: Optional[str] = None


class PullModelRequest(BaseModel):
    model: ModelName
    base_url: Optional[Endpoint] = "http://localhost:11434"
