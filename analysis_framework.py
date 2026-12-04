"""Portfolio calculations and AI insight-generation framework."""
import os, re, json, time, traceback, logging
from datetime import datetime, date
import streamlit as st
import pandas as pd
import numpy as np
from openai import OpenAI
from data_ingestion import call_arti, extract_response_text, MODEL_CHAT, MODEL_NEWS, MODEL_COUNCIL
logger = logging.getLogger("PortfolioPulseAI")

def calculate_portfolio(holdings, quote_results):

    holdings_df = pd.DataFrame(holdings)
    quotes_df = pd.DataFrame(quote_results)

    df = holdings_df.merge(
        quotes_df,
        on="ticker",
        how="left"
    )

    if df["current_price"].isna().any():

        missing = df.loc[
            df["current_price"].isna(),
            "ticker"
        ].tolist()

        raise ValueError(
            f"Missing current prices for: {missing}"
        )

    currencies = df["currency"].dropna().unique()

    if len(currencies) > 1:
        raise ValueError(
            "Mixed currencies detected. "
            "Currency conversion is not implemented."
        )

    df["market_value"] = (
        df["shares"] * df["current_price"]
    )

    df["cost_basis"] = (
        df["shares"] * df["avg_cost"]
    )

    df["unrealized_pnl"] = (
        df["market_value"] - df["cost_basis"]
    )

    df["return_pct"] = np.where(
        df["cost_basis"] != 0,
        df["unrealized_pnl"] / df["cost_basis"] * 100,
        np.nan
    )

    total_market_value = df["market_value"].sum()

    df["portfolio_weight"] = np.where(
        total_market_value != 0,
        df["market_value"] / total_market_value * 100,
        0
    )

    return df

def build_portfolio_summary(df):

    total_cost = df["cost_basis"].sum()
    total_pnl = df["unrealized_pnl"].sum()

    return {
        "total_market_value": float(
            df["market_value"].sum()
        ),
        "total_cost_basis": float(total_cost),
        "total_unrealized_pnl": float(total_pnl),
        "total_return_pct": (
            float(total_pnl / total_cost * 100)
            if total_cost != 0
            else None
        ),
        "holdings_count": int(len(df)),
        "currency": "USD"
    }

def generate_news_analysis(df):

    holdings_info = df[
        [
            "ticker",
            "shares",
            "current_price",
            "unrealized_pnl",
            "portfolio_weight"
        ]
    ].to_dict(orient="records")

    prompt = f"""
你是一名专业的美股投资新闻分析师。

请根据用户当前持仓，筛选最值得投资者关注的近期新闻。

用户持仓：
{json.dumps(holdings_info, ensure_ascii=False, indent=2)}

【分析要求】

1. 只分析用户实际持有的股票，ticker 以持仓列表为准。
2. 整个投资组合最多输出3条最重要的新闻，不要求每只股票都必须有新闻。
3. 只保留可能明显影响股价或公司基本面的重大事件。
4. 优先关注财报、业绩变化、重大产品发布、公司战略、监管政策及行业重大变化。
5. 结合用户持仓权重和盈亏情况，判断新闻的重要程度。
6. 不要添加用户没有持有的股票。
7. 不要编造新闻、日期、数据或来源。
8. 无法确认最新新闻时，明确说明。

【输出格式】

## 1. 核心新闻

最多3条，每条严格控制在以下格式：

**[股票代码] 新闻标题**

- **事件：** 一句话说明发生了什么。
- **影响：** 利好 / 利空 / 中性，一句话说明对股价的潜在影响。

## 2. 投资组合总结

- **整体情绪：** 正面 / 负面 / 混合 / 中性。
- **最大风险：** 一句话。
- **关注机会：** 一句话。

【严格输出限制】

- 全文最多200个中文字（股票代码、数字和英文不计入）。
- 最多3条新闻。
- 每条新闻最多2个要点。
- 不要逐只股票重复介绍。
- 不要写新闻背景、行业科普或冗长解释。
- 不要写开场白、结尾或额外建议。
- 如果没有重要新闻，只需说明目前没有发现值得关注的重大新闻。

最终目标：让投资者在30秒内了解持仓中最重要的新闻及其投资影响。
"""

    st.session_state["news_holdings_info"] = holdings_info
    st.session_state["news_prompt"] = prompt

    news_analysis = ""
    news_error = None

    output_dir = "./portfolio_debug"
    output_file = os.path.join(
        output_dir,
        "news_analysis.txt"
    )

    os.makedirs(output_dir, exist_ok=True)

    st.session_state["news_analysis"] = ""
    st.session_state["news_stream_error"] = None
    st.session_state["news_save_error"] = None
    st.session_state["news_analysis_file"] = output_file

    try:

        response = call_arti(
            MODEL_NEWS,
            prompt,
            temperature=0.2,
            stream=True
        )

        try:
            for chunk in response:

                if not getattr(chunk, "choices", None):
                    continue

                content = getattr(
                    chunk.choices[0].delta,
                    "content",
                    None
                )

                if content:

                    news_analysis += extract_response_text(content)

                    st.session_state["news_analysis"] = news_analysis

                    with open(
                        output_file,
                        "w",
                        encoding="utf-8"
                    ) as f:
                        f.write(news_analysis)

        finally:
            if hasattr(response, "close"):
                response.close()

    except Exception as exc:

        news_error = repr(exc)
        st.session_state["news_stream_error"] = news_error

        print(
            f"News analysis streaming interrupted: {news_error}"
        )

    finally:

        try:
            with open(
                output_file,
                "w",
                encoding="utf-8"
            ) as f:
                f.write(news_analysis)

        except Exception as save_exc:
            st.session_state["news_save_error"] = repr(save_exc)

        st.session_state["news_analysis"] = news_analysis

    return news_analysis

def generate_daily_brief(df, news_text):

    daily_brief = ""
    daily_brief_error = None
    stream_error = None
    fallback_error = None

    output_dir = "./portfolio_debug"
    output_file = os.path.join(
        output_dir,
        "daily_brief.txt"
    )

    os.makedirs(output_dir, exist_ok=True)

    st.session_state["daily_brief"] = ""
    st.session_state["daily_brief_stream_error"] = None
    st.session_state["daily_brief_save_error"] = None
    st.session_state["daily_brief_file"] = output_file

    def save_daily_brief(content):

        st.session_state["daily_brief"] = content

        try:
            with open(
                output_file,
                "w",
                encoding="utf-8"
            ) as f:
                f.write(content)

        except Exception as save_exc:
            st.session_state["daily_brief_save_error"] = repr(save_exc)
            print(f"[SAVE ERROR] {repr(save_exc)}")

    try:

        summary = build_portfolio_summary(df)

        holdings_info = df[
            [
                "ticker",
                "shares",
                "avg_cost",
                "current_price",
                "market_value",
                "unrealized_pnl",
                "return_pct",
                "portfolio_weight",
                "as_of"
            ]
        ].to_dict(orient="records")

        prompt = f"""
你是一名专业的美股投资组合分析师。

请根据用户真实持仓数据和新闻分析，生成一份简洁的每日投资组合简报。

【Portfolio Summary】

{json.dumps(summary, ensure_ascii=False, indent=2)}

【Holdings】

{json.dumps(holdings_info, ensure_ascii=False, indent=2)}

【News Analysis】

{news_text}

【输出格式】

## 1. 投资组合表现
- **整体表现：** 概括当前投资组合的盈亏情况。
- **主要贡献者：** 表现最好的1-2只股票。
- **主要拖累者：** 表现最差的1-2只股票。

## 2. 持仓重点
只分析最值得关注的3只股票。
每只股票简要说明收益率、持仓权重和主要影响因素。

## 3. 新闻与市场影响
提炼最重要的1-2条新闻及其对持仓的潜在影响。

## 4. 风险提示
最多列出3项最值得关注的风险。

## 5. 今日重点
最多3条简短的投资者关注事项。

【严格要求】

1. 使用中文。
2. 全文尽量控制在400个中文字以内。
3. 不要逐只股票重复分析。
4. 不要重新计算或修改Python提供的持仓数据。
5. 不要编造股价、财务数据或新闻。
6. 区分事实与预测。
7. 不要给出确定性投资建议。
8. 直接输出分析结果，不要写开场白。
"""

        st.session_state["daily_brief_holdings_info"] = holdings_info
        st.session_state["daily_brief_prompt"] = prompt

        print("[DAILY BRIEF] Starting generation...")
        print(f"[DAILY BRIEF] Holdings count: {len(holdings_info)}")
        print(f"[DAILY BRIEF] News length: {len(str(news_text))}")

        response = None

        try:

            response = call_arti(
                MODEL_CHAT,
                prompt,
                temperature=0.3,
                stream=True
            )

            if isinstance(response, (str, dict)):
                daily_brief = extract_response_text(response)

                if daily_brief:
                    save_daily_brief(daily_brief)

            else:

                for chunk in response:

                    if not getattr(chunk, "choices", None):
                        continue

                    content = getattr(
                        chunk.choices[0].delta,
                        "content",
                        None
                    )

                    if content:
                        daily_brief += extract_response_text(content)
                        save_daily_brief(daily_brief)

                print(
                    f"[STREAM COMPLETE] "
                    f"Received {len(daily_brief)} characters."
                )

        except Exception as exc:

            stream_error = repr(exc)
            print(f"[STREAM ERROR] {stream_error}")

        finally:

            if response is not None and hasattr(response, "close"):
                try:
                    response.close()
                except Exception as close_exc:
                    print(f"[STREAM CLOSE WARNING] {repr(close_exc)}")

        if not daily_brief.strip():

            print(
                "[FALLBACK] Streaming returned no content. "
                "Trying non-streaming API request..."
            )

            try:

                fallback_response = call_arti(
                    MODEL_CHAT,
                    prompt,
                    temperature=0.3,
                    stream=False
                )

                daily_brief = extract_response_text(
                    fallback_response
                )

                if daily_brief and daily_brief.strip():

                    save_daily_brief(daily_brief)

                    print(
                        f"[FALLBACK SUCCESS] "
                        f"Received {len(daily_brief)} characters."
                    )

                else:

                    print(
                        "[FALLBACK WARNING] "
                        "Non-streaming response was also empty."
                    )

            except Exception as exc:

                fallback_error = repr(exc)
                print(f"[FALLBACK ERROR] {fallback_error}")

        if stream_error or fallback_error:

            daily_brief_error = (
                f"Stream error: {stream_error}\n"
                f"Fallback error: {fallback_error}"
            )

            st.session_state["daily_brief_stream_error"] = daily_brief_error

        save_daily_brief(daily_brief)

        if daily_brief.strip():

            print(
                f"[DAILY BRIEF COMPLETE] "
                f"Output length: {len(daily_brief)} characters."
            )

        else:

            print(
                "[DAILY BRIEF FAILED] "
                "No content received from either API request."
            )

    except Exception as exc:

        daily_brief_error = repr(exc)

        st.session_state["daily_brief_stream_error"] = daily_brief_error

        print(
            f"[DAILY BRIEF PREPARATION ERROR] {daily_brief_error}"
        )

        save_daily_brief(daily_brief)

    return daily_brief

def generate_council_analysis(df):
    """
    Council model strategy:

    Primary:
        arti-council

    Fallback:
        arti-chat

    The fallback block NEVER calls arti-council again.

    Supports:
    - Streaming and non-streaming responses
    - Retry for temporary API errors
    - Automatic model fallback
    - Partial output saving
    - Error traceback logging
    - Actual model tracking
    """

    council_analysis = ""

    stream_errors = []
    fallback_errors = []

    model_used = None

    output_dir = "./portfolio_debug"
    os.makedirs(output_dir, exist_ok=True)

    output_file = os.path.join(
        output_dir,
        "council_analysis.txt"
    )

    error_file = os.path.join(
        output_dir,
        "council_error.txt"
    )

    st.session_state["council_analysis"] = ""
    st.session_state["council_model_used"] = None
    st.session_state["council_stream_error"] = None
    st.session_state["council_save_error"] = None
    st.session_state["council_analysis_file"] = output_file
    st.session_state["council_error_file"] = error_file

    # --------------------------------------------------------
    # Helper 1: Extract text from ARTi content
    # --------------------------------------------------------

    def extract_council_content(content):

        if content is None:
            return ""

        if isinstance(content, str):
            return content

        if isinstance(content, list):

            parts = []

            for item in content:

                if isinstance(item, str):
                    parts.append(item)

                elif isinstance(item, dict):

                    item_text = (
                        item.get("text")
                        or item.get("content")
                        or ""
                    )

                    if item_text:
                        parts.append(str(item_text))

                else:

                    item_text = getattr(item, "text", None)

                    if item_text:
                        parts.append(str(item_text))

            return "".join(parts)

        if isinstance(content, dict):

            return str(
                content.get("text")
                or content.get("content")
                or ""
            )

        return str(content)

    # --------------------------------------------------------
    # Helper 2: Extract text from streaming chunks
    # --------------------------------------------------------

    def extract_chunk_text(chunk):

        if chunk is None:
            return ""

        if isinstance(chunk, dict):

            choices = chunk.get("choices") or []

            if choices:

                first_choice = choices[0]
                delta = first_choice.get("delta") or {}

                content = delta.get("content")

                if content is not None:
                    return extract_council_content(content)

                message = first_choice.get("message") or {}
                content = message.get("content")

                if content is not None:
                    return extract_council_content(content)

            if chunk.get("text") is not None:
                return str(chunk["text"])

            if chunk.get("content") is not None:
                return extract_council_content(chunk["content"])

            return ""

        choices = getattr(chunk, "choices", None)

        if choices:

            first_choice = choices[0]
            delta = getattr(first_choice, "delta", None)

            if delta is not None:

                content = getattr(delta, "content", None)

                if content is not None:
                    return extract_council_content(content)

            message = getattr(first_choice, "message", None)

            if message is not None:

                content = getattr(message, "content", None)

                if content is not None:
                    return extract_council_content(content)

        content = getattr(chunk, "content", None)

        if content is not None:
            return extract_council_content(content)

        text_value = getattr(chunk, "text", None)

        if text_value is not None:
            return str(text_value)

        return ""

    # --------------------------------------------------------
    # Helper 3: Save Council output
    # --------------------------------------------------------

    def save_council_analysis(content):

        nonlocal council_analysis

        content = str(content or "")
        council_analysis = content

        st.session_state["council_analysis"] = content

        try:

            with open(
                output_file,
                "w",
                encoding="utf-8"
            ) as f:
                f.write(content)

        except Exception as save_exc:

            save_error = traceback.format_exc()

            st.session_state["council_save_error"] = (
                f"{repr(save_exc)}\n{save_error}"
            )

            print(
                f"[COUNCIL SAVE ERROR] {repr(save_exc)}"
            )

    # --------------------------------------------------------
    # Helper 4: Save errors
    # --------------------------------------------------------

    def save_council_errors():

        all_errors = []

        if stream_errors:
            all_errors.append(
                "========== PRIMARY MODEL ERRORS ==========\n"
                + "\n\n".join(stream_errors)
            )

        if fallback_errors:
            all_errors.append(
                "========== FALLBACK MODEL ERRORS ==========\n"
                + "\n\n".join(fallback_errors)
            )

        if st.session_state.get("council_save_error"):
            all_errors.append(
                "========== SAVE ERROR ==========\n"
                + st.session_state["council_save_error"]
            )

        error_text = "\n\n".join(all_errors)

        st.session_state["council_stream_error"] = (
            error_text if error_text else None
        )

        try:

            with open(
                error_file,
                "w",
                encoding="utf-8"
            ) as f:

                f.write(
                    error_text or "No API errors recorded."
                )

        except Exception as exc:

            print(
                f"[COUNCIL ERROR LOG SAVE FAILED] {repr(exc)}"
            )

    # --------------------------------------------------------
    # Helper 5: Determine whether error is retryable
    # --------------------------------------------------------

    def is_retryable_error(exc):

        status_code = getattr(
            exc,
            "status_code",
            None
        )

        if status_code is None:

            response_obj = getattr(
                exc,
                "response",
                None
            )

            status_code = getattr(
                response_obj,
                "status_code",
                None
            )

        if status_code in [
            408, 409, 425, 429,
            500, 502, 503, 504
        ]:
            return True

        error_text = str(exc).lower()

        retryable_keywords = [
            "502",
            "503",
            "504",
            "429",
            "bad gateway",
            "gateway timeout",
            "service unavailable",
            "timed out",
            "timeout",
            "connection error",
            "connection reset",
            "temporarily unavailable",
            "server error",
            "incomplete chunked read",
            "kernel_route_unhandled"
        ]

        return any(
            keyword in error_text
            for keyword in retryable_keywords
        )

    # --------------------------------------------------------
    # Helper 6: Run one model with streaming
    # --------------------------------------------------------


    def run_streaming_model(model, prompt, max_attempts=2):

        nonlocal model_used

        for attempt in range(1, max_attempts + 1):

            response = None
            current_attempt_text = ""

            print(
                f"[COUNCIL STREAM] Model={model}, "
                f"Attempt {attempt}/{max_attempts}"
            )

            try:

                response = call_arti(
                    model,
                    prompt,
                    temperature=0.3,
                    stream=True
                )

                if response is None:
                    raise RuntimeError(
                        "Streaming API returned None."
                    )

                if isinstance(response, (str, dict)):

                    current_attempt_text = extract_response_text(
                        response
                    )

                else:

                    for chunk in response:

                        chunk_text = extract_chunk_text(chunk)

                        if chunk_text:

                            current_attempt_text += chunk_text

                            # 每收到一段内容就保存
                            save_council_analysis(
                                current_attempt_text
                            )

                if current_attempt_text.strip():

                    model_used = model

                    save_council_analysis(
                        current_attempt_text.strip()
                    )

                    print(
                        f"[COUNCIL STREAM SUCCESS] "
                        f"Model={model}, "
                        f"Characters={len(current_attempt_text)}"
                    )

                    return current_attempt_text.strip()

                raise RuntimeError(
                    "Streaming completed but returned no text."
                )

            except Exception as exc:

                # --------------------------------------------
                # 关键修改：
                # 先检查是否已经收到部分回答
                # --------------------------------------------

                partial_text = current_attempt_text.strip()

                if partial_text:

                    model_used = model

                    save_council_analysis(partial_text)

                    print(
                        f"[COUNCIL PARTIAL RESPONSE] "
                        f"Model={model}, "
                        f"Characters={len(partial_text)}"
                    )

                    print(
                        f"[COUNCIL PARTIAL RESPONSE] "
                        f"Stream interrupted, but existing "
                        f"content will be returned directly. "
                        f"Exception={repr(exc)}"
                    )

                    # arti-chat 已经返回部分内容：
                    # 直接使用，不重试、不调用非流式接口、
                    # 不将该异常添加到页面错误日志。
                    return partial_text

                # --------------------------------------------
                # 没有任何回答内容，才记录错误
                # --------------------------------------------

                error_detail = (
                    f"Model: {model}\n"
                    f"Attempt {attempt}/{max_attempts}\n"
                    f"Error: {repr(exc)}\n\n"
                    f"{traceback.format_exc()}"
                )

                stream_errors.append(error_detail)

                print(
                    f"[COUNCIL STREAM ERROR] "
                    f"Model={model}, Error={repr(exc)}"
                )

                if (
                    attempt < max_attempts
                    and is_retryable_error(exc)
                ):

                    wait_time = 3 * attempt

                    print(
                        f"[COUNCIL RETRY] "
                        f"Waiting {wait_time} seconds."
                    )

                    time.sleep(wait_time)

                else:
                    break

            finally:

                if response is not None and hasattr(response, "close"):

                    try:
                        response.close()

                    except Exception as close_exc:

                        print(
                            f"[COUNCIL CLOSE WARNING] "
                            f"{repr(close_exc)}"
                        )

        return ""


    # --------------------------------------------------------
    # Helper 7: Run one model with non-streaming
    # --------------------------------------------------------

    def run_non_streaming_model(model, prompt, max_attempts=1):

        nonlocal model_used

        for attempt in range(1, max_attempts + 1):

            print(
                f"[COUNCIL NON-STREAMING] "
                f"Model={model}, "
                f"Attempt {attempt}/{max_attempts}"
            )

            try:

                response = call_arti(
                    model,
                    prompt,
                    temperature=0.3,
                    stream=False
                )

                result = extract_response_text(response)
                result = str(result or "").strip()

                if not result:
                    raise RuntimeError(
                        "Non-streaming response was empty."
                    )

                model_used = model

                save_council_analysis(result)

                print(
                    f"[COUNCIL NON-STREAMING SUCCESS] "
                    f"Model={model}, "
                    f"Characters={len(result)}"
                )

                return result

            except Exception as exc:

                error_detail = (
                    f"Model: {model}\n"
                    f"Attempt {attempt}/{max_attempts}\n"
                    f"Error: {repr(exc)}\n\n"
                    f"{traceback.format_exc()}"
                )

                fallback_errors.append(error_detail)

                print(
                    f"[COUNCIL NON-STREAMING ERROR] "
                    f"Model={model}, Error={repr(exc)}"
                )

                if (
                    attempt < max_attempts
                    and is_retryable_error(exc)
                ):

                    wait_time = 3 * attempt
                    time.sleep(wait_time)

                else:
                    break

        return ""

    # --------------------------------------------------------
    # 1. Validate portfolio data
    # --------------------------------------------------------

    try:

        if df is None or df.empty:
            raise ValueError(
                "Portfolio dataframe is empty."
            )

        required_columns = [
            "ticker",
            "shares",
            "avg_cost",
            "current_price",
            "market_value",
            "unrealized_pnl",
            "return_pct",
            "portfolio_weight"
        ]

        missing_columns = [
            col for col in required_columns
            if col not in df.columns
        ]

        if missing_columns:
            raise ValueError(
                "Missing required columns: "
                + ", ".join(missing_columns)
            )

        holdings_info = df[
            required_columns
        ].to_dict(orient="records")

        st.session_state["council_holdings_info"] = holdings_info

        print(
            f"[COUNCIL] Holdings count: {len(holdings_info)}"
        )

        # ----------------------------------------------------
        # 2. Build Masters Roundtable prompt
        # ----------------------------------------------------

        prompt = f"""
你是一支专业的投资研究委员会（Masters Roundtable）。

请针对用户当前美股投资组合，从不同专业角度进行讨论，
最终形成简洁、客观、有实际参考价值的投资组合分析。

【用户当前持仓】

{json.dumps(holdings_info, ensure_ascii=False, indent=2, default=str)}

【讨论角色】

1. 基本面分析师（Fundamental Analyst）
关注公司竞争优势、业务增长、盈利能力和基本面风险。

2. 技术分析师（Technical Analyst）
关注股价趋势、市场情绪和技术面风险。
没有可验证的技术数据时，不得编造指标。

3. 宏观分析师（Macro Analyst）
关注利率、通胀、美元、经济周期及行业影响。

4. 风险经理（Risk Manager）
关注持仓集中度、潜在相关性、下行风险和风险敞口。

5. 投资组合策略师（Portfolio Strategist）
综合各方观点，评估整体投资组合的风险收益结构。

【输出格式】

## 1. Roundtable Discussion
总结五个角色最重要的观点，每个角色最多2条。

## 2. Bull Case
列出最多2条支持当前投资组合的积极因素。

## 3. Bear Case
列出最多2条可能导致投资组合表现不佳的因素。

## 4. Key Risks
列出最多3项最重要的风险。

## 5. Portfolio-Level Assessment
简要评价当前组合的主要优势、弱点和风险敞口。

## 6. Key Questions to Monitor
列出未来最值得跟踪的3个问题。

【严格要求】

1. 全部使用中文。
2. 全文尽量控制在600个中文字以内。
3. 不要逐只股票重复介绍。
4. 不要编造实时行情、技术指标、财务数据或新闻。
5. 区分已知事实、分析假设和专业观点。
6. 持仓数据以Python提供的数据为准。
7. 不要给出确定性的收益预测或投资承诺。
8. 直接输出分析结果，不要写开场白或额外结尾。
"""

        st.session_state["council_prompt"] = prompt

        print("[COUNCIL] Prompt prepared.")
        print(f"[COUNCIL] Prompt length: {len(prompt)} characters.")

        # ----------------------------------------------------
        # 3. PRIMARY MODEL: arti-council
        # ----------------------------------------------------

        print(
            "[COUNCIL] Starting primary model: arti-council"
        )

        council_analysis = run_streaming_model(
            MODEL_COUNCIL,
            prompt,
            max_attempts=2
        )

        # If Council streaming failed, try Council non-streaming once.
        if not council_analysis.strip():

            print(
                "[COUNCIL] arti-council streaming failed. "
                "Trying arti-council non-streaming once."
            )

            council_analysis = run_non_streaming_model(
                MODEL_COUNCIL,
                prompt,
                max_attempts=1
            )

        # ----------------------------------------------------
        # 4. FALLBACK MODEL: arti-chat
        # ----------------------------------------------------

        # IMPORTANT:
        # This fallback section calls MODEL_CHAT only.
        # It does NOT call MODEL_COUNCIL again.

        if not council_analysis.strip():

            print(
                "[COUNCIL FALLBACK] "
                "arti-council failed. "
                "Switching to arti-chat."
            )

            council_analysis = run_streaming_model(
                MODEL_CHAT,
                prompt,
                max_attempts=2
            )

        # If arti-chat streaming also fails, use non-streaming arti-chat.
        if not council_analysis.strip():

            print(
                "[COUNCIL FALLBACK] "
                "arti-chat streaming failed. "
                "Trying arti-chat non-streaming."
            )

            council_analysis = run_non_streaming_model(
                MODEL_CHAT,
                prompt,
                max_attempts=1
            )

        # ----------------------------------------------------
        # 5. Final result and error handling
        # ----------------------------------------------------

        if council_analysis.strip():

            save_council_analysis(
                council_analysis.strip()
            )

            st.session_state["council_model_used"] = model_used

            save_council_errors()

            print(
                "[COUNCIL COMPLETE] "
                f"Actual model used: {model_used}"
            )

            print(
                f"[COUNCIL COMPLETE] "
                f"Output length: {len(council_analysis)} characters."
            )

            return council_analysis

        save_council_errors()

        error_message = (
            "Masters Roundtable 暂时无法生成分析结果。\n\n"
            "arti-council 和 arti-chat 均未返回有效内容。\n\n"
            "请展开下方的 Council API Error Details 查看具体原因。"
        )

        save_council_analysis(error_message)

        st.session_state["council_model_used"] = None

        print(
            "[COUNCIL FAILED] Both models returned no usable content."
        )

        return error_message

    except Exception as exc:

        error_detail = (
            f"Council preparation failed: {repr(exc)}\n\n"
            f"{traceback.format_exc()}"
        )

        stream_errors.append(error_detail)

        save_council_errors()

        error_message = (
            "Masters Roundtable 分析准备失败。\n\n"
            f"错误信息：{repr(exc)}"
        )

        save_council_analysis(error_message)

        logger.exception(
            "[COUNCIL PREPARATION ERROR]"
        )

        return error_message

def validate_holdings(input_df):

    if input_df is None or input_df.empty:
        raise ValueError(
            "Please enter at least one stock holding."
        )

    df = input_df.copy()

    df["ticker"] = (
        df["ticker"]
        .astype(str)
        .str.strip()
        .str.upper()
    )

    if df["ticker"].eq("").any():
        raise ValueError(
            "Ticker cannot be empty."
        )

    if df["ticker"].duplicated().any():

        duplicates = df.loc[
            df["ticker"].duplicated(),
            "ticker"
        ].tolist()

        raise ValueError(
            f"Duplicate tickers found: {duplicates}"
        )

    df["shares"] = pd.to_numeric(
        df["shares"],
        errors="coerce"
    )

    df["avg_cost"] = pd.to_numeric(
        df["avg_cost"],
        errors="coerce"
    )

    if df[["shares", "avg_cost"]].isna().any().any():
        raise ValueError(
            "Shares and average cost must be numeric."
        )

    if (df["shares"] <= 0).any():
        raise ValueError(
            "Shares must be greater than zero."
        )

    if (df["avg_cost"] < 0).any():
        raise ValueError(
            "Average cost cannot be negative."
        )

    return df.to_dict(orient="records")

