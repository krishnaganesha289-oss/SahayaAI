import requests


OLLAMA_URL = "http://localhost:11434"
OLLAMA_MODEL = "llama3.2:3b"


class OllamaServiceError(RuntimeError):
    """Raised when Ollama cannot provide a valid completion."""


class OllamaUnavailableError(OllamaServiceError):
    """Raised when the local Ollama server cannot be reached."""


def check_ollama_connection():
    try:
        response = requests.get(f"{OLLAMA_URL}/api/tags", timeout=5)
        response.raise_for_status()
        data = response.json()
        installed_models = [
            model.get("name", "") for model in data.get("models", [])
        ]
    except requests.exceptions.RequestException as error:
        return False, f"Could not connect to Ollama: {error}"
    except (ValueError, TypeError, AttributeError) as error:
        return False, f"Could not read the Ollama response: {error}"

    model_available = any(
        name == OLLAMA_MODEL or name.startswith(OLLAMA_MODEL + ":")
        for name in installed_models
    )
    if model_available:
        return True, f"Ollama is running and {OLLAMA_MODEL} is available."

    return False, (
        f"Ollama is running, but {OLLAMA_MODEL} was not found. "
        "Check the installed models."
    )


def generate_completion(prompt, options):
    try:
        response = requests.post(
            f"{OLLAMA_URL}/api/generate",
            json={
                "model": OLLAMA_MODEL,
                "prompt": prompt,
                "stream": False,
                "options": options,
            },
            timeout=(10, 300),
        )
        response.raise_for_status()
    except requests.exceptions.Timeout as error:
        raise OllamaUnavailableError(
            "Ollama took too long to respond."
        ) from error
    except requests.exceptions.ConnectionError as error:
        raise OllamaUnavailableError(
            "Cannot connect to Ollama. Make sure Ollama is running."
        ) from error
    except requests.exceptions.RequestException as error:
        raise OllamaServiceError(
            f"Ollama returned a network or HTTP error: {error}"
        ) from error

    try:
        data = response.json()
    except ValueError as error:
        raise OllamaServiceError(
            "Ollama returned an invalid response."
        ) from error

    if not isinstance(data, dict):
        raise OllamaServiceError("Ollama returned an invalid response.")

    answer = data.get("response")
    if not isinstance(answer, str) or not answer.strip():
        raise OllamaServiceError("Ollama returned an empty response.")

    return answer.strip()
