"""LLM wrapper for OpenAI integration."""
import json
import logging
import time
from typing import Any, Optional, Union
from openai import OpenAI, OpenAIError, RateLimitError, APITimeoutError
from config import settings

logger = logging.getLogger(__name__)


class LLMClient:
    """Wrapper for OpenAI API with retry logic and structured outputs."""
    
    def __init__(
        self,
        api_key: Optional[str] = None,
        model: Optional[str] = None,
        timeout: Optional[int] = None,
        max_retries: Optional[int] = None
    ):
        """Initialize LLM client.
        
        Args:
            api_key: OpenAI API key. Defaults to settings.
            model: Model to use. Defaults to settings.
            timeout: Request timeout in seconds. Defaults to settings.
            max_retries: Maximum number of retries. Defaults to settings.
        """
        self.api_key = api_key or settings.openai_api_key
        self.model = model or settings.openai_model
        self.timeout = timeout or settings.openai_timeout
        self.max_retries = max_retries or settings.openai_max_retries
        
        self.client = OpenAI(
            api_key=self.api_key,
            timeout=self.timeout
        )
        
        logger.info(f"Initialized LLM client with model: {self.model}")
    
    def _retry_with_backoff(self, func, *args, **kwargs) -> Any:
        """Execute function with exponential backoff retry logic.
        
        Args:
            func: Function to execute
            *args: Function arguments
            **kwargs: Function keyword arguments
            
        Returns:
            Function result
            
        Raises:
            Exception: If all retries fail
        """
        last_exception = None
        
        for attempt in range(self.max_retries):
            try:
                return func(*args, **kwargs)
            except RateLimitError as e:
                last_exception = e
                wait_time = 2 ** attempt  # Exponential backoff: 1, 2, 4 seconds
                logger.warning(f"Rate limit hit. Retrying in {wait_time}s... (attempt {attempt + 1}/{self.max_retries})")
                time.sleep(wait_time)
            except APITimeoutError as e:
                last_exception = e
                logger.warning(f"Request timeout. Retrying... (attempt {attempt + 1}/{self.max_retries})")
                time.sleep(1)
            except OpenAIError as e:
                last_exception = e
                logger.error(f"OpenAI API error: {e}")
                # Don't retry on other API errors
                raise
        
        # All retries failed
        logger.error(f"All {self.max_retries} retries failed")
        raise last_exception
    
    def generate_text(
        self,
        prompt: str,
        system_message: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: Optional[int] = None
    ) -> str:
        """Generate text completion.
        
        Args:
            prompt: User prompt
            system_message: System message for context
            temperature: Sampling temperature (0-2)
            max_tokens: Maximum tokens to generate
            
        Returns:
            Generated text
        """
        messages = []
        
        if system_message:
            messages.append({"role": "system", "content": system_message})
        
        messages.append({"role": "user", "content": prompt})
        
        def _call_api():
            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens
            )
            return response.choices[0].message.content
        
        start_time = time.time()
        result = self._retry_with_backoff(_call_api)
        elapsed_ms = (time.time() - start_time) * 1000
        
        logger.info(f"LLM text generation completed in {elapsed_ms:.0f}ms")
        return result
    
    def generate_json(
        self,
        prompt: str,
        system_message: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: Optional[int] = None
    ) -> dict[str, Any]:
        """Generate structured JSON output.
        
        Args:
            prompt: User prompt
            system_message: System message for context
            temperature: Sampling temperature (0-2)
            max_tokens: Maximum tokens to generate
            
        Returns:
            Parsed JSON object
            
        Raises:
            ValueError: If response is not valid JSON
        """
        messages = []
        
        if system_message:
            messages.append({"role": "system", "content": system_message})
        
        messages.append({"role": "user", "content": prompt})
        
        def _call_api():
            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens,
                response_format={"type": "json_object"}
            )
            return response.choices[0].message.content
        
        start_time = time.time()
        result_text = self._retry_with_backoff(_call_api)
        elapsed_ms = (time.time() - start_time) * 1000
        
        try:
            result_json = json.loads(result_text)
            logger.info(f"LLM JSON generation completed in {elapsed_ms:.0f}ms")
            return result_json
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse JSON response: {e}")
            logger.debug(f"Raw response: {result_text}")
            
            # Try to extract JSON from markdown code blocks
            if "```json" in result_text:
                try:
                    json_start = result_text.find("```json") + 7
                    json_end = result_text.find("```", json_start)
                    json_text = result_text[json_start:json_end].strip()
                    result_json = json.loads(json_text)
                    logger.info("Successfully extracted JSON from markdown")
                    return result_json
                except Exception:
                    pass
            
            raise ValueError(f"Invalid JSON response from LLM: {e}")
    
    def chat(
        self,
        messages: list[dict[str, str]],
        temperature: float = 0.7,
        max_tokens: Optional[int] = None,
        json_mode: bool = False
    ) -> Union[str, dict[str, Any]]:
        """Multi-turn chat completion.
        
        Args:
            messages: List of message dicts with "role" and "content"
            temperature: Sampling temperature (0-2)
            max_tokens: Maximum tokens to generate
            json_mode: Whether to use JSON response format
            
        Returns:
            Generated text or parsed JSON
        """
        def _call_api():
            kwargs = {
                "model": self.model,
                "messages": messages,
                "temperature": temperature,
                "max_tokens": max_tokens
            }
            
            if json_mode:
                kwargs["response_format"] = {"type": "json_object"}
            
            response = self.client.chat.completions.create(**kwargs)
            return response.choices[0].message.content
        
        start_time = time.time()
        result_text = self._retry_with_backoff(_call_api)
        elapsed_ms = (time.time() - start_time) * 1000
        
        if json_mode:
            try:
                result_json = json.loads(result_text)
                logger.info(f"LLM chat (JSON) completed in {elapsed_ms:.0f}ms")
                return result_json
            except json.JSONDecodeError as e:
                logger.error(f"Failed to parse JSON response: {e}")
                raise ValueError(f"Invalid JSON response from LLM: {e}")
        else:
            logger.info(f"LLM chat completed in {elapsed_ms:.0f}ms")
            return result_text


# Global LLM client instance
llm_client = LLMClient()

