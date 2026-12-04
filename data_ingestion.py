"""ARTi data ingestion and response parsing utilities for PortfolioPulse AI."""
import os, json, re, time, logging
from datetime import datetime, date
import streamlit as st
import pandas as pd
import numpy as np
from openai import OpenAI

ARTI_BASE_URL = "https://api.artifin.ai/functions/v1/public-api/v1"
MODEL_CHAT = "arti-chat"
MODEL_NEWS = "arti-news"
MODEL_COUNCIL = "arti-council"
logger = logging.getLogger("PortfolioPulseAI")

def get_arti_client():

    # Recommended:
    # Set ARTI_API_KEY as an environment variable.
    # Alternatively, configure it in Streamlit secrets.
    api_key = os.getenv("ARTI_API_KEY")
    if not api_key:
        try:
            api_key = st.secrets.get("ARTI_API_KEY")
        except Exception:
            api_key = None

    if not api_key:
        try:
            api_key = st.secrets.get("ARTI_API_KEY")
        except Exception:
            api_key = None

    if not api_key:
        raise ValueError(
            "ARTI_API_KEY not found. "
            "Please configure your ARTi API Key "
            "in environment variables or Streamlit secrets."
        )

    return OpenAI(
        api_key=api_key,
        base_url=ARTI_BASE_URL,
        timeout=180,
        max_retries=2
    )

def extract_response_text(response):
    """
    Normalize ARTi responses:
    - string
    - list
    - dictionary
    - OpenAI-compatible ChatCompletion object
    """

    if response is None:
        return ""

    if isinstance(response, str):
        return response

    if isinstance(response, list):
        parts = []

        for item in response:
            if isinstance(item, str):
                parts.append(item)

            elif isinstance(item, dict):
                parts.append(
                    str(item.get("text") or item.get("content") or "")
                )

            else:
                parts.append(
                    str(getattr(item, "text", "") or "")
                )

        return "".join(parts)

    if isinstance(response, dict):

        if "choices" in response:
            choices = response.get("choices") or []

            if choices:
                message = choices[0].get("message", {})
                content = message.get("content", "")

                if isinstance(content, list):
                    return extract_response_text(content)

                return content or ""

        if "content" in response:
            return extract_response_text(response["content"])

        if "output_text" in response:
            return str(response["output_text"] or "")

        return json.dumps(
            response,
            ensure_ascii=False,
            default=str
        )

    choices = getattr(response, "choices", None)

    if choices:
        message = getattr(choices[0], "message", None)

        if message is not None:
            content = getattr(message, "content", None)

            if content is not None:
                return extract_response_text(content)

    output_text = getattr(response, "output_text", None)

    if output_text:
        return str(output_text)

    return str(response)

def call_arti(model, prompt, temperature=0.2, stream=False):

    client = get_arti_client()

    response = client.chat.completions.create(
        model=model,
        messages=[
            {
                "role": "system",
                "content": (
                    "You are a professional financial research assistant. "
                    "Provide accurate, structured, evidence-based analysis. "
                    "Never fabricate market data or financial facts."
                )
            },
            {
                "role": "user",
                "content": prompt
            }
        ],
        temperature=temperature,
        stream=stream
    )

    if stream:
        return response

    return extract_response_text(response)

def get_stock_quote_from_arti(ticker):

    prompt = f"""
请查询美股 {ticker} 的最新行情。

请重点查询最近一个完整交易日的官方收盘价。

要求：

1. 股票代码必须严格使用 {ticker}。
2. 优先提供最近一个完整交易日的官方收盘价。
3. 明确说明价格、货币单位和行情日期。
4. 如果可以获取盘中价格，也可以说明，但必须区分盘中价格和收盘价。
5. 不允许编造价格。
6. 如果无法确认价格，请明确说明。
7. 不要将新闻标题中的普通单词解释为股票代码。

请用中文回答。

请尽量按照以下格式表达：

股票代码：
股票名称：
最新收盘价：XXX 美元
前收盘价：
涨跌额：
涨跌幅：
数据时点：YYYY-MM-DD
行情说明：
"""

    client = get_arti_client()

    response = client.chat.completions.create(
        model=MODEL_NEWS,
        messages=[
            {
                "role": "user",
                "content": f"{ticker}实时股价？"
            }
        ],
        stream=True,
        temperature=0
    )

    full_text = ""

    try:
        for chunk in response:

            if not getattr(chunk, "choices", None):
                continue

            delta = chunk.choices[0].delta
            content = getattr(delta, "content", None)

            if content:
                full_text += extract_response_text(content)

    finally:
        if hasattr(response, "close"):
            response.close()

    return full_text

def extract_closing_price(text):

    if not text or not isinstance(text, str):
        raise ValueError("ARTi returned an empty quote response.")

    text = text.replace(",", "")
    text = text.replace("，", "")
    text = text.replace("**", "")
    text = text.replace("*", "")

    closing_patterns = [

        r"(?:最新|最近|上一交易日|前一交易日)?\s*收盘价"
        r"\s*(?:为|是|：|:|=)?\s*"
        r"(?:USD\s*)?\$?\s*(\d+(?:\.\d+)?)",

        r"收盘\s*(?:价格|价)"
        r"\s*(?:为|是|：|:|=)?\s*"
        r"(?:USD\s*)?\$?\s*(\d+(?:\.\d+)?)",

        r"(?:latest|previous|last)\s+closing\s+price"
        r"\s*(?:is|:|=)?\s*\$?\s*(\d+(?:\.\d+)?)",

        r"closing\s+price"
        r"\s*(?:is|:|=)?\s*\$?\s*(\d+(?:\.\d+)?)"
    ]

    for pattern in closing_patterns:

        match = re.search(
            pattern,
            text,
            flags=re.IGNORECASE
        )

        if match:
            price = float(match.group(1))

            if price > 0:
                return price

    latest_patterns = [

        r"(?:最新可查到的价格|最新价格|当前价格|当前股价|"
        r"最新股价|实时价格|实时股价|最新行情价格|"
        r"最新行情|盘中价格|盘中股价|最后一分钟的价格|"
        r"最新报价|当前报价)"
        r"\s*(?:是|为|：|:|=)?\s*"
        r"(?:USD\s*)?\$?\s*(\d+(?:\.\d+)?)",

        r"(?:股价|价格|报价)"
        r"\s*(?:目前|当前|最新)?\s*"
        r"(?:是|为|：|:|=)\s*"
        r"(?:USD\s*)?\$?\s*(\d+(?:\.\d+)?)",

        r"(?:latest|current|live|intraday)\s+"
        r"(?:available\s+)?(?:stock\s+)?price"
        r"\s*(?:is|:|=)?\s*\$?\s*(\d+(?:\.\d+)?)",

        r"(?:last|most recent)\s+(?:traded\s+)?price"
        r"\s*(?:is|:|=)?\s*\$?\s*(\d+(?:\.\d+)?)"
    ]

    for pattern in latest_patterns:

        match = re.search(
            pattern,
            text,
            flags=re.IGNORECASE
        )

        if match:
            price = float(match.group(1))

            if price > 0:
                return price

    price_keywords = [
        "收盘", "股价", "价格", "报价", "盘中",
        "最新", "现价", "price", "quote", "traded"
    ]

    for line in text.splitlines():

        if not any(
            keyword.lower() in line.lower()
            for keyword in price_keywords
        ):
            continue

        matches = re.findall(
            r"(?:USD\s*)?\$\s*(\d+(?:\.\d+)?)|"
            r"(\d+(?:\.\d+)?)\s*(?:美元|美金|USD)",
            line,
            flags=re.IGNORECASE
        )

        for match in matches:

            value = match[0] or match[1]

            if value:
                price = float(value)

                if price > 0:
                    return price

    numbers = re.findall(
        r"\$\s*(\d+(?:\.\d+)?)|"
        r"(\d+(?:\.\d+)?)\s*(?:美元|美金|USD)",
        text,
        flags=re.IGNORECASE
    )

    for match in numbers:

        value = match[0] or match[1]

        if value:
            price = float(value)

            if price > 0:
                return price

    raise ValueError(
        "ARTi did not return a valid numerical stock price. "
        "Please retry the quote request.\n\n"
        f"ARTi response:\n{text}"
    )

def extract_quote_date(text):

    if not text:
        return None

    match = re.search(
        r"(20\d{2})[-/](\d{1,2})[-/](\d{1,2})",
        text
    )

    if match:
        try:
            return date(
                int(match.group(1)),
                int(match.group(2)),
                int(match.group(3))
            ).isoformat()
        except ValueError:
            pass

    match = re.search(
        r"(20\d{2})\s*年\s*(\d{1,2})\s*月\s*(\d{1,2})\s*日",
        text
    )

    if match:
        try:
            return date(
                int(match.group(1)),
                int(match.group(2)),
                int(match.group(3))
            ).isoformat()
        except ValueError:
            pass

    return None

def fetch_live_quotes(holdings):

    quote_results = []
    raw_responses = {}

    progress = st.progress(0)
    status = st.empty()

    total = len(holdings)

    MAX_ATTEMPTS = 5
    RETRY_DELAY = 2

    for i, holding in enumerate(holdings):

        ticker = holding["ticker"].upper()

        success = False
        last_error = None

        for attempt in range(1, MAX_ATTEMPTS + 1):

            status.info(
                f"Fetching ARTi quote: {ticker} "
                f"({i + 1}/{total}) | "
                f"Attempt {attempt}/{MAX_ATTEMPTS}"
            )

            try:

                raw_text = get_stock_quote_from_arti(ticker)

                raw_responses[ticker] = raw_text

                st.session_state["raw_quote_response"] = json.dumps(
                    raw_responses,
                    ensure_ascii=False,
                    indent=2
                )

                price = extract_closing_price(raw_text)
                quote_date = extract_quote_date(raw_text)

                if price is None or price <= 0:
                    raise ValueError(
                        f"Invalid stock price returned for {ticker}"
                    )

                quote_results.append({
                    "ticker": ticker,
                    "current_price": price,
                    "currency": "USD",
                    "as_of": quote_date,
                    "source": "ARTi arti-news",
                    "price_type": "Latest Closing Price",
                    "raw_response": raw_text
                })

                success = True

                print(
                    f"[SUCCESS] {ticker}: "
                    f"${price:.2f} | "
                    f"Attempt {attempt}/{MAX_ATTEMPTS}"
                )

                break

            except Exception as e:

                last_error = str(e)

                print(
                    f"[RETRY] {ticker} failed. "
                    f"Attempt {attempt}/{MAX_ATTEMPTS}. "
                    f"Error: {last_error}"
                )

                st.session_state["raw_quote_response"] = json.dumps(
                    raw_responses,
                    ensure_ascii=False,
                    indent=2
                )

                if attempt < MAX_ATTEMPTS:

                    wait_time = RETRY_DELAY * (2 ** (attempt - 1))

                    status.warning(
                        f"{ticker} request failed. "
                        f"Retrying in {wait_time} seconds... "
                        f"({attempt}/{MAX_ATTEMPTS})"
                    )

                    time.sleep(wait_time)

        if not success:

            progress.empty()
            status.empty()

            raise RuntimeError(
                f"Failed to retrieve quote for {ticker} "
                f"after {MAX_ATTEMPTS} attempts.\n\n"
                f"Last error: {last_error}"
            )

        progress.progress((i + 1) / total)
        time.sleep(0.5)

    progress.empty()
    status.empty()

    print(
        f"[COMPLETE] Successfully retrieved "
        f"{len(quote_results)}/{total} stock quotes."
    )

    return quote_results

