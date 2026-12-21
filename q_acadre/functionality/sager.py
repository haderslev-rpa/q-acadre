import asyncio
import math
from typing import Any
from urllib.parse import quote

from playwright.async_api import APIResponse, Page

ACADRE_BASE_URL = "https://esdhwebfront.intern.udcit.dk"

ACADRE_CASE_URL = (
    f"{ACADRE_BASE_URL}/Frontend/CM/Case"
)

ACADRE_GRID_API_URL = (
    f"{ACADRE_BASE_URL}/Frontend/CM/Case/GetGridContextData"
)

ACADRE_CASE_DETAILS_URL = (
    f"{ACADRE_BASE_URL}/Frontend/CM/Case/Details"
)


def _default_sorting_columns() -> list[dict[str, str]]:
    """
    Returnerer Acadres standardsortering.

    Returns:
        Liste med sortering efter seneste ændringsdato.
    """
    return [
        {
            "ColumnKey": "case-last-modification-date",
            "Direction": "desc",
        }
    ]


def _default_custom_fields() -> list[dict[str, Any]]:
    """
    Returnerer Acadres standarddefinitioner for df14 til df18.

    Returns:
        Liste med custom-field-definitioner.
    """
    custom_fields = []

    for index, db_name in enumerate(
        ["df14", "df15", "df16", "df17", "df18"]
    ):
        custom_fields.append(
            {
                "ControlId": (
                    f"custom-field-no-group-{db_name}"
                ),
                "ControlSelector": (
                    "html>body>section:eq(0)>div"
                    ">div:eq(2)>div:eq(1)>div:eq(1)"
                    ">form>div:eq(2)>div:eq(0)"
                    ">div:eq(1)>div:eq(1)>div"
                    f">div:eq(2)>div:eq({index})>div>div"
                ),
                "DbName": db_name,
                "DataType": "DateTime",
                "IsListType": False,
            }
        )

    return custom_fields


async def case_search(
    page: Page,
    filter_key: str,
    page_size: int = 50,
    sorting_columns: list[dict[str, Any]] | None = None,
    case_type: str = "",
    responsible_unit: str = "",
    identifier: str = "SearchCases",
    start_page_index: int = 0,
    request_delay_seconds: float = 0,
) -> dict[str, Any]:
    """
    Udfører almindelig sagsøgning og henter automatisk alle sider.

    Args:
        page:
            Acadre-siden fra launch_acadre().

        filter_key:
            Søgeteksten, eksempelvis "aktindsigt".

        page_size:
            Antal resultater pr. API-kald.

        sorting_columns:
            Valgfri Acadre-sortering.

        case_type:
            Valgfri sagstype.

        responsible_unit:
            Valgfri ansvarlig enhed.

        identifier:
            Acadres identifier. Normalt "SearchCases".

        start_page_index:
            Første side, der skal hentes. Normalt 0.

        request_delay_seconds:
            Valgfri pause mellem API-kaldene.

    Returns:
        Dictionary med:

        {
            "items": alle resultater,
            "total_count": samlet antal,
            "pages_fetched": antal hentede sider,
            "page_size": anvendt sidestørrelse,
            "raw_first_response": første rå Acadre-svar
        }
    """
    if not isinstance(filter_key, str):
        raise ValueError(
            "filter_key skal være en tekststreng."
        )

    base_payload = {
        "Identifier": identifier,
        "PageSize": page_size,
        "PageIndex": start_page_index,
        "SortingColumns": (
            sorting_columns
            if sorting_columns is not None
            else _default_sorting_columns()
        ),
        "IsFullSearch": False,
        "CaseType": case_type,
        "FilterKey": filter_key,
        "ResponsibleUnit": responsible_unit,
    }

    referer = (
        f"{ACADRE_CASE_URL}"
        f"?IsFullSearch=False"
        f"&SearchKey={quote(filter_key)}"
    )

    return await _fetch_all_pages(
        page=page,
        base_payload=base_payload,
        referer=referer,
        start_page_index=start_page_index,
        request_delay_seconds=request_delay_seconds,
        operation_name="Acadre case_search",
    )

# ============================================================
# START: search_case_by_number
# ============================================================

async def search_case_by_number(
    page: Page,
    case_number: str,
    page_size: int = 20,
    page_index: int = 0,
    timeout_ms: int = 120_000,
) -> dict[str, Any]:
    """
    Søger efter et konkret sagsnummer via Acadres API.

    API-kald:
        POST /Frontend/CM/Case/GetGridContextData

    Browserfanen navigeres ikke. Kaldet foretages gennem den
    eksisterende Playwright BrowserContext, så Acadre-cookies
    genbruges automatisk.

    Args:
        page:
            Den aktive Acadre-side fra launch_acadre().
        case_number:
            Sagsnummeret, eksempelvis "26/20909".
        page_size:
            Antal søgeresultater, Acadre må returnere.
        page_index:
            Indeks på resultatsiden. Første side er 0.
        timeout_ms:
            Maksimal ventetid på API-kaldet.

    Returns:
        Dictionary med:

        {
            "case_number": "26/20909",
            "items": [
                {
                    "case_id": "761237",
                    "type": "Case",
                    "case_url": "...",
                    "case_number": "26/20909",
                    "case_type": "EJSAG",
                    "description": "...",
                    "status": "B - Under behandling",
                    "title": "...",
                    "values": {...},
                    "raw_item": {...},
                    "is_exact_match": True,
                }
            ],
            "exact_matches": [...],
            "result_count": 1,
            "exact_match_count": 1,
            "page_size": 20,
            "page_index": 0,
            "raw_response": {...},
        }
    """
    if not isinstance(case_number, str):
        raise TypeError(
            "case_number skal være en tekststreng."
        )

    normalized_case_number = case_number.strip()

    if not normalized_case_number:
        raise ValueError(
            "case_number må ikke være tom."
        )

    if (
        isinstance(page_size, bool)
        or not isinstance(page_size, int)
    ):
        raise TypeError(
            "page_size skal være et helt tal."
        )

    if page_size < 1:
        raise ValueError(
            "page_size skal være mindst 1."
        )

    if (
        isinstance(page_index, bool)
        or not isinstance(page_index, int)
    ):
        raise TypeError(
            "page_index skal være et helt tal."
        )

    if page_index < 0:
        raise ValueError(
            "page_index må ikke være negativ."
        )

    if (
        isinstance(timeout_ms, bool)
        or not isinstance(timeout_ms, int)
    ):
        raise TypeError(
            "timeout_ms skal være et helt tal."
        )

    if timeout_ms < 1:
        raise ValueError(
            "timeout_ms skal være mindst 1."
        )

    request_payload = {
        "Identifier": "SearchCases",
        "PageSize": page_size,
        "PageIndex": page_index,
        "SortingColumns": [
            {
                "ColumnKey": (
                    "case-last-modification-date"
                ),
                "Direction": "desc",
            }
        ],
        "IsFullSearch": False,
        "CaseType": "",
        "FilterKey": normalized_case_number,
        "ResponsibleUnit": "",
    }

    referer = (
        f"{ACADRE_CASE_URL}"
        f"?IsFullSearch=False"
        f"&SearchKey={quote(normalized_case_number)}"
    )

    print()
    print(
        "Søger efter Acadre-sag via API: "
        f"{normalized_case_number}"
    )

    response = await page.context.request.post(
        ACADRE_GRID_API_URL,
        headers={
            "Accept": (
                "application/json, text/javascript, "
                "*/*; q=0.01"
            ),
            "Content-Type": (
                "application/json; charset=UTF-8"
            ),
            "Origin": ACADRE_BASE_URL,
            "Referer": referer,
            "X-Requested-With": "XMLHttpRequest",
        },
        data=request_payload,
        timeout=timeout_ms,
    )

    response_data = await _read_json_response(
        response=response,
        operation_name=(
            "Acadre-søgning efter sagsnummer "
            f"'{normalized_case_number}'"
        ),
    )

    raw_items = _extract_items(
        response_data
    )

    normalized_items: list[dict[str, Any]] = []

    for raw_item in raw_items:
        if not isinstance(raw_item, dict):
            continue

        values_by_key: dict[str, Any] = {}
        links_by_key: dict[str, str] = {}

        raw_values = raw_item.get(
            "Values",
            [],
        )

        if isinstance(raw_values, list):
            for value_item in raw_values:
                if not isinstance(value_item, dict):
                    continue

                key = value_item.get("Key")

                if not isinstance(key, str):
                    continue

                normalized_key = key.strip()

                if not normalized_key:
                    continue

                values_by_key[normalized_key] = (
                    value_item.get("Value")
                )

                link = value_item.get("Link")

                if (
                    isinstance(link, str)
                    and link.strip()
                ):
                    links_by_key[normalized_key] = (
                        link.strip()
                    )

        returned_case_number = values_by_key.get(
            "case-sequence-number"
        )

        relative_case_url = links_by_key.get(
            "case-sequence-number"
        )

        if not relative_case_url:
            relative_case_url = links_by_key.get(
                "case-icon"
            )

        case_url = None

        if relative_case_url:
            if relative_case_url.startswith(
                ("http://", "https://")
            ):
                case_url = relative_case_url
            else:
                case_url = (
                    f"{ACADRE_BASE_URL}"
                    f"{relative_case_url}"
                )

        raw_case_id = raw_item.get("Id")

        case_id = (
            str(raw_case_id).strip()
            if raw_case_id is not None
            else None
        )

        is_exact_match = (
            isinstance(returned_case_number, str)
            and returned_case_number.strip().casefold()
            == normalized_case_number.casefold()
        )

        normalized_item = {
            "case_id": case_id,
            "type": raw_item.get("Type"),
            "case_url": case_url,
            "case_number": returned_case_number,
            "case_type": values_by_key.get(
                "case-type"
            ),
            "description": values_by_key.get(
                "case-description"
            ),
            "status": values_by_key.get(
                "case-status"
            ),
            "title": values_by_key.get(
                "case-title-text"
            ),
            "values": values_by_key,
            "links": links_by_key,
            "is_exact_match": is_exact_match,
            "raw_item": raw_item,
        }

        normalized_items.append(
            normalized_item
        )

    exact_matches = [
        item
        for item in normalized_items
        if item["is_exact_match"]
    ]

    print(
        f"HTTP-status fra Acadre: {response.status}"
    )
    print(
        f"Antal søgeresultater: "
        f"{len(normalized_items)}"
    )
    print(
        f"Antal præcise matches: "
        f"{len(exact_matches)}"
    )

    return {
        "case_number": normalized_case_number,
        "items": normalized_items,
        "exact_matches": exact_matches,
        "result_count": len(normalized_items),
        "exact_match_count": len(exact_matches),
        "page_size": page_size,
        "page_index": page_index,
        "raw_response": response_data,
    }


# ============================================================
# SLUT: search_case_by_number
# ============================================================

async def case_search_full(
    page: Page,
    page_size: int = 50,
    sorting_columns: list[dict[str, Any]] | None = None,
    identifier: str = "SearchCases",
    start_page_index: int = 0,
    request_delay_seconds: float = 0,
    title: str = "",
    status: str = "",
    year: str = "",
    sequence: str = "",
    comment: str = "",
    content: str = "",
    case_type: str = "",
    responsible_user: str = "",
    responsible_unit: str = "",
    created_date_from: str = "",
    created_date_to: str = "",
    modified_date_from: str = "",
    modified_date_to: str = "",
    closed_date_from: str = "",
    closed_date_to: str = "",
    deadline_date_from: str = "",
    deadline_date_to: str = "",
    case_created_date_from: str = "",
    case_created_date_to: str = "",
    obs_date_from: str = "",
    obs_date_to: str = "",
    discard_date_from: str = "",
    discard_date_to: str = "",
    deletion_date_from: str = "",
    deletion_date_to: str = "",
    public_access_level: str = "",
    access_code: str = "",
    access_group: str = "",
    facets: str = "[]",
    discard_code: str = "",
    deletion_code: str = "",
    archive_part: str = "",
    is_principle: str = "",
    multi_case_title: str = "",
    multi_case_year: str = "",
    multi_case_sequence: str = "",
    multi_case_type: str = "",
    multi_case_responsible_user: str = "",
    multi_case_modified_date_from: str = "",
    multi_case_modified_date_to: str = "",
    multi_case_creation_date_from: str = "",
    multi_case_creation_date_to: str = "",
    external_number: str = "",
    active_case: str = "true",
    favorite_case: str = "false",
    own_case: str = "false",
    is_insight: str = "false",
    priority: str = "",
    phase_name: str = "",
    group_name: str = "",
    decision_name: str = "",
    awaiting_name: str = "",
    custom_field_search_values: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """
    Udfører full search og henter automatisk alle resultatsider.

    Alle felter fra det observerede Acadre-request kan gives som input.

    OBS: VIRKER IKKE AT SØGE PÅ TILE!!

    Returns:
        Dictionary med alle samlede resultater:

        {
            "items": alle resultater,
            "total_count": samlet antal,
            "pages_fetched": antal hentede sider,
            "page_size": anvendt sidestørrelse,
            "raw_first_response": første rå Acadre-svar
        }
    """
    base_payload = {
        "Identifier": identifier,
        "PageSize": page_size,
        "PageIndex": start_page_index,
        "SortingColumns": (
            sorting_columns
            if sorting_columns is not None
            else _default_sorting_columns()
        ),
        "IsFullSearch": True,
        "Title": title,
        "Status": status,
        "Year": year,
        "Sequence": sequence,
        "Comment": comment,
        "Content": content,
        "CaseType": case_type,
        "ResponsibleUser": responsible_user,
        "ResponsibleUnit": responsible_unit,
        "CreatedDateFrom": created_date_from,
        "CreatedDateTo": created_date_to,
        "ModifiedDateFrom": modified_date_from,
        "ModifiedDateTo": modified_date_to,
        "ClosedDateFrom": closed_date_from,
        "ClosedDateTo": closed_date_to,
        "DeadlineDateFrom": deadline_date_from,
        "DeadlineDateTo": deadline_date_to,
        "CaseCreatedDateFrom": case_created_date_from,
        "CaseCreatedDateTo": case_created_date_to,
        "OBSDateFrom": obs_date_from,
        "OBSDateTo": obs_date_to,
        "DiscardDateFrom": discard_date_from,
        "DiscardDateTo": discard_date_to,
        "DeletionDateFrom": deletion_date_from,
        "DeletionDateTo": deletion_date_to,
        "PublicAccessLevel": public_access_level,
        "AccessCode": access_code,
        "AccessGroup": access_group,
        "Facets": facets,
        "DiscardCode": discard_code,
        "DeletionCode": deletion_code,
        "ArchivePart": archive_part,
        "IsPrinciple": is_principle,
        "MultiCaseTitle": multi_case_title,
        "MultiCaseYear": multi_case_year,
        "MultiCaseSequence": multi_case_sequence,
        "MultiCaseType": multi_case_type,
        "MultiCaseResponsibleUser": multi_case_responsible_user,
        "MultiCaseModifiedDateFrom": multi_case_modified_date_from,
        "MultiCaseModifiedDateTo": multi_case_modified_date_to,
        "MultiCaseCreationDateFrom": multi_case_creation_date_from,
        "MultiCaseCreationDateTo": multi_case_creation_date_to,
        "ExternalNumber": external_number,
        "ActiveCase": active_case,
        "FavoriteCase": favorite_case,
        "OwnCase": own_case,
        "IsInsight": is_insight,
        "Priority": priority,
        "PhaseName": phase_name,
        "GroupName": group_name,
        "DecisionName": decision_name,
        "AwaitingName": awaiting_name,
        "CustomFieldSearchValues": (
            custom_field_search_values
            if custom_field_search_values is not None
            else _default_custom_fields()
        ),
    }

    return await _fetch_all_pages(
        page=page,
        base_payload=base_payload,
        referer=f"{ACADRE_CASE_URL}?IsFullSearch=True",
        start_page_index=start_page_index,
        request_delay_seconds=request_delay_seconds,
        operation_name="Acadre case_search_full",
    )


async def _fetch_all_pages(
    page: Page,
    base_payload: dict[str, Any],
    referer: str,
    start_page_index: int,
    request_delay_seconds: float,
    operation_name: str,
) -> dict[str, Any]:
    """
    Henter automatisk alle sider fra Acadre.

    Første svar bruges til at finde:

    - Den samlede mængde resultater
    - Listen med resultater
    - Antal nødvendige sider

    Returns:
        Et samlet resultat med alle items.
    """
    page_size = base_payload["PageSize"]

    if page_size < 1:
        raise ValueError(
            "page_size skal være mindst 1."
        )

    if start_page_index < 0:
        raise ValueError(
            "start_page_index må ikke være negativ."
        )

    if request_delay_seconds < 0:
        raise ValueError(
            "request_delay_seconds må ikke være negativ."
        )

    first_response = await _fetch_page(
        page=page,
        payload={
            **base_payload,
            "PageIndex": start_page_index,
        },
        referer=referer,
        operation_name=operation_name,
    )

    first_items = _extract_items(first_response)
    total_count = _extract_total_count(first_response)

    all_items = list(first_items)
    pages_fetched = 1

    if total_count is None:
        print(
            "Acadre-svaret indeholder ikke et genkendeligt "
            "totalfelt."
        )
        print(
            "Fortsætter derfor side for side, indtil Acadre "
            "returnerer færre resultater end PageSize."
        )

        next_page_index = start_page_index + 1

        while len(first_items) == page_size:
            if request_delay_seconds > 0:
                await asyncio.sleep(
                    request_delay_seconds
                )

            response_data = await _fetch_page(
                page=page,
                payload={
                    **base_payload,
                    "PageIndex": next_page_index,
                },
                referer=referer,
                operation_name=operation_name,
            )

            page_items = _extract_items(response_data)

            if not page_items:
                break

            all_items.extend(page_items)
            pages_fetched += 1

            if len(page_items) < page_size:
                break

            first_items = page_items
            next_page_index += 1

        total_count = len(all_items)

    else:
        remaining_count = max(
            total_count - len(first_items),
            0,
        )

        remaining_pages = math.ceil(
            remaining_count / page_size
        )

        print(
            f"Samlet antal resultater: {total_count}"
        )
        print(
            f"Resultater på første side: {len(first_items)}"
        )
        print(
            f"Resterende resultater: {remaining_count}"
        )
        print(
            f"Resterende API-kald: {remaining_pages}"
        )

        for offset in range(1, remaining_pages + 1):
            page_index = start_page_index + offset

            if request_delay_seconds > 0:
                await asyncio.sleep(
                    request_delay_seconds
                )

            response_data = await _fetch_page(
                page=page,
                payload={
                    **base_payload,
                    "PageIndex": page_index,
                },
                referer=referer,
                operation_name=operation_name,
            )

            page_items = _extract_items(response_data)

            if not page_items:
                print(
                    f"PageIndex {page_index} returnerede "
                    "ingen resultater. Pagination stoppes."
                )
                break

            all_items.extend(page_items)
            pages_fetched += 1

            print(
                f"Hentet PageIndex {page_index}: "
                f"{len(page_items)} resultater. "
                f"Samlet hentet: {len(all_items)} af "
                f"{total_count}."
            )

    if (
        total_count is not None
        and len(all_items) > total_count
    ):
        all_items = all_items[:total_count]

    return {
        "items": all_items,
        "total_count": total_count,
        "pages_fetched": pages_fetched,
        "page_size": page_size,
        "raw_first_response": first_response,
    }


async def _fetch_page(
    page: Page,
    payload: dict[str, Any],
    referer: str,
    operation_name: str,
) -> dict[str, Any] | list:
    """
    Henter ét PageIndex fra Acadre.

    Returns:
        Acadres JSON-svar for den pågældende side.
    """
    page_index = payload["PageIndex"]

    print(
        f"Sender {operation_name}, "
        f"PageIndex={page_index}..."
    )

    response = await page.context.request.post(
        ACADRE_GRID_API_URL,
        headers={
            "Accept": (
                "application/json, text/javascript, "
                "*/*; q=0.01"
            ),
            "Content-Type": (
                "application/json; charset=UTF-8"
            ),
            "Origin": ACADRE_BASE_URL,
            "Referer": referer,
            "X-Requested-With": "XMLHttpRequest",
        },
        data=payload,
        timeout=120_000,
    )

    return await _read_json_response(
        response=response,
        operation_name=(
            f"{operation_name}, "
            f"PageIndex={page_index}"
        ),
    )


async def _read_json_response(
    response: APIResponse,
    operation_name: str,
) -> dict[str, Any] | list:
    """
    Validerer HTTP-svaret og returnerer JSON.

    Returns:
        Dictionary eller liste fra Acadre.
    """
    if not response.ok:
        response_text = await response.text()

        raise RuntimeError(
            f"{operation_name} fejlede.\n"
            f"HTTP-status: {response.status}\n"
            f"Svar fra Acadre:\n"
            f"{response_text}"
        )

    try:
        return await response.json()

    except Exception as error:
        response_text = await response.text()

        raise RuntimeError(
            f"{operation_name} returnerede ikke gyldigt JSON.\n"
            f"HTTP-status: {response.status}\n"
            f"Svar fra Acadre:\n"
            f"{response_text}"
        ) from error


def _extract_items(
    response_data: dict[str, Any] | list[Any],
) -> list:
    """
    Finder resultatlisten i Acadre-svaret.

    Understøtter blandt andet:

    - Data
    - data
    - Items
    - items
    - Rows
    - rows
    - Results
    - results

    Returns:
        Listen med resultater.
    """
    if isinstance(response_data, list):
        return response_data

    item_keys = (
        "Data",
        "data",
        "Items",
        "items",
        "Rows",
        "rows",
        "Results",
        "results",
    )

    for key in item_keys:
        value = response_data.get(key)

        if isinstance(value, list):
            return value

    for value in response_data.values():
        if isinstance(value, dict):
            nested_items = _extract_items(value)

            if nested_items:
                return nested_items

    raise RuntimeError(
        "Kunne ikke finde resultatlisten i Acadre-svaret. "
        f"Felter på øverste niveau: "
        f"{list(response_data.keys())}"
    )


def _extract_total_count(
    response_data: dict[str, Any] | list[Any],
) -> int | None:
    """
    Finder det samlede antal resultater i Acadre-svaret.

    Understøtter blandt andet:

    - Total
    - total
    - TotalCount
    - totalCount
    - Count
    - count
    - RecordCount
    - recordsTotal

    Returns:
        Samlet antal som heltal eller None.
    """
    if isinstance(response_data, list):
        return None

    total_keys = (
        "Total",
        "total",
        "TotalCount",
        "totalCount",
        "total_count",
        "Count",
        "count",
        "RecordCount",
        "recordCount",
        "recordsTotal",
    )

    for key in total_keys:
        value = response_data.get(key)

        if (
            isinstance(value, int)
            and not isinstance(value, bool)
        ):
            return value

        if (
            isinstance(value, str)
            and value.isdigit()
        ):
            return int(value)

    for value in response_data.values():
        if isinstance(value, dict):
            nested_total = _extract_total_count(value)

            if nested_total is not None:
                return nested_total

    return None

# ============================================================
# START: get_case_by_id
# ============================================================

async def get_case_by_id(
    page: Page,
    case_id: str | int,
    timeout_ms: int = 120_000,
) -> dict[str, Any]:
    """
    Åbner en Acadre-sag direkte via caseId og henter de oplysninger,
    der vises på detaljesiden.

    Funktionen forsøger at hente:
    - Formularfelter: input, select og textarea.
    - Label/værdi-par fra definition lists.
    - Label/værdi-par fra tabeller.
    - Label/værdi-par fra almindelige Acadre-containere.
    - Al synlig tekst fra sidens primære indhold.

    Returns:
        {
            "case_id": "761319",
            "case_url": "...",
            "title": "...",
            "fields": {...},
            "visible_text": "...",
            "diagnostics": {...},
        }
    """
    if isinstance(case_id, bool):
        raise ValueError(
            "case_id må ikke være en bool-værdi."
        )

    normalized_case_id = str(case_id).strip()

    if not normalized_case_id:
        raise ValueError(
            "case_id må ikke være tom."
        )

    if not normalized_case_id.isdigit():
        raise ValueError(
            "case_id skal være et positivt helt tal."
        )

    if int(normalized_case_id) <= 0:
        raise ValueError(
            "case_id skal være større end 0."
        )

    if timeout_ms < 1:
        raise ValueError(
            "timeout_ms skal være mindst 1."
        )

    case_url = (
        f"{ACADRE_CASE_DETAILS_URL}"
        f"?caseId={quote(normalized_case_id, safe='')}"
    )

    print()
    print(
        "Åbner Acadre-sag direkte med "
        f"caseId={normalized_case_id}..."
    )

    try:
        response = await page.goto(
            case_url,
            wait_until="domcontentloaded",
            timeout=timeout_ms,
        )
    except Exception as error:
        raise RuntimeError(
            "Acadre-sagen kunne ikke åbnes for "
            f"caseId '{normalized_case_id}'."
        ) from error

    if response is not None and not response.ok:
        raise RuntimeError(
            f"Acadre returnerede HTTP-status {response.status}, "
            f"da sagen med caseId "
            f"'{normalized_case_id}' blev åbnet."
        )

    try:
        await page.wait_for_load_state(
            "networkidle",
            timeout=30_000,
        )
    except Exception:
        print(
            "Sagen blev ikke networkidle inden 30 sekunder. "
            "Fortsætter, fordi DOM'en blev indlæst."
        )

    expected_url_part = (
        "/Frontend/CM/Case/Details"
        f"?caseId={normalized_case_id}"
    )

    if expected_url_part not in page.url:
        raise RuntimeError(
            "Acadre endte ikke på den forventede detaljeside.\n"
            f"Forventede caseId: {normalized_case_id}\n"
            f"Aktuel URL: {page.url}"
        )

    page_title = (await page.title()).strip()

    extraction_result = await page.locator("body").evaluate(
        """
        body => {
            const normalize = value => {
                return (value || "")
                    .replace(/\\u00a0/g, " ")
                    .replace(/[ \\t]+/g, " ")
                    .replace(/\\n[ \\t]+/g, "\\n")
                    .replace(/\\n{3,}/g, "\\n\\n")
                    .trim();
            };

            const isVisible = element => {
                if (!element) {
                    return false;
                }

                const style = window.getComputedStyle(element);

                return (
                    style.display !== "none" &&
                    style.visibility !== "hidden" &&
                    element.getAttribute("aria-hidden") !== "true" &&
                    element.getClientRects().length > 0
                );
            };

            const fields = {};

            const addField = (rawLabel, rawValue) => {
                const label = normalize(rawLabel)
                    .replace(/[:*]+$/, "")
                    .trim();

                const value = normalize(rawValue);

                if (!label || !value || label === value) {
                    return;
                }

                let uniqueLabel = label;
                let number = 2;

                while (
                    Object.prototype.hasOwnProperty.call(
                        fields,
                        uniqueLabel
                    )
                ) {
                    if (fields[uniqueLabel] === value) {
                        return;
                    }

                    uniqueLabel = `${label} (${number})`;
                    number += 1;
                }

                fields[uniqueLabel] = value;
            };

            /*
             * 1. Klassiske formularfelter.
             */
            const formElements = body.querySelectorAll(
                "input, select, textarea"
            );

            for (const element of formElements) {
                if (!isVisible(element)) {
                    continue;
                }

                const type = (
                    element.getAttribute("type") || ""
                ).toLowerCase();

                if (
                    type === "hidden" ||
                    type === "password" ||
                    type === "submit" ||
                    type === "button" ||
                    type === "file"
                ) {
                    continue;
                }

                let value = "";

                if (element.tagName === "SELECT") {
                    const selectedOption =
                        element.options[element.selectedIndex];

                    value = selectedOption
                        ? selectedOption.textContent
                        : "";
                } else if (
                    type === "checkbox" ||
                    type === "radio"
                ) {
                    if (!element.checked) {
                        continue;
                    }

                    value = element.value || "true";
                } else {
                    value = element.value || "";
                }

                let label = "";

                if (element.id) {
                    const escapedId = CSS.escape(element.id);

                    const explicitLabel = body.querySelector(
                        `label[for="${escapedId}"]`
                    );

                    if (explicitLabel) {
                        label = explicitLabel.textContent;
                    }
                }

                if (!label) {
                    const surroundingLabel =
                        element.closest("label");

                    if (surroundingLabel) {
                        label = surroundingLabel.textContent;
                    }
                }

                if (!label) {
                    label =
                        element.getAttribute("aria-label") ||
                        element.getAttribute("placeholder") ||
                        element.getAttribute("name") ||
                        element.id ||
                        "";
                }

                addField(label, value);
            }

            /*
             * 2. Definition lists:
             *
             * <dt>Sagsnummer</dt>
             * <dd>...</dd>
             */
            const definitionTerms =
                body.querySelectorAll("dt");

            for (const term of definitionTerms) {
                if (!isVisible(term)) {
                    continue;
                }

                let valueElement = term.nextElementSibling;

                while (
                    valueElement &&
                    valueElement.tagName !== "DD"
                ) {
                    valueElement =
                        valueElement.nextElementSibling;
                }

                if (
                    valueElement &&
                    isVisible(valueElement)
                ) {
                    addField(
                        term.innerText,
                        valueElement.innerText
                    );
                }
            }

            /*
             * 3. Tabelrækker.
             *
             * Første celle bruges som label.
             * De resterende celler bruges som værdi.
             */
            const tableRows =
                body.querySelectorAll("tr");

            for (const row of tableRows) {
                if (!isVisible(row)) {
                    continue;
                }

                const cells = Array.from(
                    row.querySelectorAll(":scope > th, :scope > td")
                ).filter(isVisible);

                if (cells.length < 2) {
                    continue;
                }

                const label = cells[0].innerText;

                const value = cells
                    .slice(1)
                    .map(cell => normalize(cell.innerText))
                    .filter(Boolean)
                    .join(" | ");

                addField(label, value);
            }

            /*
             * 4. Almindelige label/værdi-containere.
             *
             * Understøtter flere typiske klassenavne uden at være
             * afhængig af ét bestemt Acadre-layout.
             */
            const possibleRows = body.querySelectorAll(
                ".form-group, " +
                ".field, " +
                ".form-field, " +
                ".display-field, " +
                ".control-group, " +
                ".row"
            );

            const labelSelector = [
                "label",
                ".label",
                ".field-label",
                ".control-label",
                ".display-label",
                "[class*='label']"
            ].join(", ");

            const valueSelector = [
                ".value",
                ".field-value",
                ".control-value",
                ".display-field",
                ".form-control-static",
                "[class*='value']"
            ].join(", ");

            for (const row of possibleRows) {
                if (!isVisible(row)) {
                    continue;
                }

                const labelElement =
                    row.querySelector(labelSelector);

                const valueElement =
                    row.querySelector(valueSelector);

                if (
                    labelElement &&
                    valueElement &&
                    labelElement !== valueElement &&
                    isVisible(labelElement) &&
                    isVisible(valueElement)
                ) {
                    addField(
                        labelElement.innerText,
                        valueElement.innerText
                    );
                }
            }

            /*
             * 5. Hent al synlig tekst.
             *
             * main foretrækkes, så navigation og standardsidehoved
             * ikke fylder unødigt i outputtet.
             */
            const contentElement =
                body.querySelector("main") ||
                body.querySelector("[role='main']") ||
                body.querySelector(".main-content") ||
                body.querySelector("#content") ||
                body.querySelector(".content") ||
                body;

            const visibleText = normalize(
                contentElement.innerText
            );

            return {
                fields,
                visibleText,
                diagnostics: {
                    formElementCount:
                        formElements.length,
                    definitionTermCount:
                        definitionTerms.length,
                    tableRowCount:
                        tableRows.length,
                    possibleRowCount:
                        possibleRows.length,
                    iframeCount:
                        body.querySelectorAll("iframe").length,
                },
            };
        }
        """
    )

    fields = extraction_result["fields"]
    visible_text = extraction_result["visibleText"]
    diagnostics = extraction_result["diagnostics"]

    print()
    print(
        f"Sagen med caseId={normalized_case_id} blev åbnet."
    )
    print(f"Aktuel URL: {page.url}")
    print(f"Antal fundne label/værdi-par: {len(fields)}")
    print(f"Diagnostik: {diagnostics}")

    if visible_text:
        print()
        print("=" * 60)
        print("SYNLIG TEKST FRA ACADRE")
        print("=" * 60)
        print(visible_text)
        print("=" * 60)
    else:
        print(
            "Der blev ikke fundet synlig tekst i hoveddokumentet."
        )

    return {
        "case_id": normalized_case_id,
        "case_url": page.url,
        "title": page_title,
        "fields": fields,
        "visible_text": visible_text,
        "diagnostics": diagnostics,
    }


# ============================================================
# SLUT: get_case_by_id
# ============================================================

# ============================================================
# START: get_case_details_by_id
# ============================================================

async def get_case_details_by_id(
    page: Page,
    case_id: str | int,
    timeout_ms: int = 120_000,
) -> dict[str, Any]:
    """
    Henter en Acadre-sag via et autentificeret GET-kald.

    HTML-svaret parses til en dictionary med sagstitel,
    sagsstatus og sagens label/værdi-felter.

    Browserfanen navigeres ikke til sagen.
    """
    from html.parser import HTMLParser
    from urllib.parse import quote

    if isinstance(case_id, bool):
        raise ValueError(
            "case_id må ikke være en bool-værdi."
        )

    normalized_case_id = str(case_id).strip()

    if not normalized_case_id:
        raise ValueError(
            "case_id må ikke være tom."
        )

    if not normalized_case_id.isdigit():
        raise ValueError(
            "case_id skal være et positivt helt tal."
        )

    if int(normalized_case_id) <= 0:
        raise ValueError(
            "case_id skal være større end 0."
        )

    if (
        isinstance(timeout_ms, bool)
        or not isinstance(timeout_ms, int)
    ):
        raise TypeError(
            "timeout_ms skal være et helt tal."
        )

    if timeout_ms < 1:
        raise ValueError(
            "timeout_ms skal være mindst 1."
        )

    request_url = (
        f"{ACADRE_CASE_DETAILS_URL}"
        f"?caseId={quote(normalized_case_id, safe='')}"
    )

    print()
    print(
        "Henter Acadre-sag via GET-kald: "
        f"caseId={normalized_case_id}"
    )

    response = await page.context.request.get(
        request_url,
        headers={
            "Accept": (
                "text/html,application/xhtml+xml,"
                "application/xml;q=0.9,*/*;q=0.8"
            ),
            "Referer": (
                f"{ACADRE_BASE_URL}/Frontend/CM/"
            ),
        },
        timeout=timeout_ms,
    )

    response_text = await response.text()

    print(
        f"HTTP-status fra Acadre: {response.status}"
    )

    if not response.ok:
        raise RuntimeError(
            "Acadre GET-kaldet fejlede.\n"
            f"CaseId: {normalized_case_id}\n"
            f"HTTP-status: {response.status}\n"
            f"Svar fra Acadre:\n"
            f"{response_text[:2_000]}"
        )

    content_type = response.headers.get(
        "content-type",
        "",
    )

    if "<html" not in response_text.casefold():
        raise RuntimeError(
            "Acadre returnerede HTTP-success, men svaret "
            "indeholder ikke et HTML-dokument.\n"
            f"Content-Type: {content_type}"
        )

    class CaseDetailsParser(HTMLParser):
        """
        Parser de relevante elementer i Acadres HTML-svar.
        """

        def __init__(self) -> None:
            super().__init__(
                convert_charrefs=True
            )

            self.page_title_parts: list[str] = []
            self.case_title_parts: list[str] = []
            self.case_status_parts: list[str] = []
            self.fields: dict[str, str] = {}

            self.active_tags: list[str] = []
            self.active_classes: list[set[str]] = []

            self.in_page_title = False
            self.in_case_title = False
            self.in_case_status = False
            self.in_form_group = False
            self.in_label = False

            self.current_label_parts: list[str] = []
            self.current_group_text_parts: list[str] = []
            self.form_group_depth = 0

        @staticmethod
        def normalize_text(
            values: list[str],
        ) -> str:
            return " ".join(
                " ".join(values).split()
            ).strip()

        def handle_starttag(
            self,
            tag: str,
            attrs,
        ) -> None:
            attributes = {
                name: value or ""
                for name, value in attrs
            }

            classes = set(
                attributes.get(
                    "class",
                    "",
                ).split()
            )

            self.active_tags.append(tag)
            self.active_classes.append(classes)

            if tag == "title":
                self.in_page_title = True

            if "header-title" in classes:
                self.in_case_title = True

            if "boble" in classes:
                self.in_case_status = True

            if "form-group" in classes:
                if not self.in_form_group:
                    self.in_form_group = True
                    self.form_group_depth = 1
                    self.current_label_parts = []
                    self.current_group_text_parts = []
                else:
                    self.form_group_depth += 1

            elif self.in_form_group and tag not in {
                "br",
                "hr",
                "img",
                "input",
                "meta",
                "link",
            }:
                self.form_group_depth += 1

            if (
                self.in_form_group
                and tag in {"label", "h3"}
            ):
                self.in_label = True

        def handle_startendtag(
            self,
            tag: str,
            attrs,
        ) -> None:
            # Input, meta og lignende har ingen tekst,
            # som er relevant for sagens viste oplysninger.
            return

        def handle_data(
            self,
            data: str,
        ) -> None:
            text = data.strip()

            if not text:
                return

            if self.in_page_title:
                self.page_title_parts.append(text)

            if self.in_case_title:
                self.case_title_parts.append(text)

            if self.in_case_status:
                self.case_status_parts.append(text)

            if self.in_form_group:
                self.current_group_text_parts.append(text)

                if self.in_label:
                    self.current_label_parts.append(text)

        def handle_endtag(
            self,
            tag: str,
        ) -> None:
            if tag == "title":
                self.in_page_title = False

            if self.in_case_title and tag == "span":
                current_classes = (
                    self.active_classes[-1]
                    if self.active_classes
                    else set()
                )

                if "header-title" in current_classes:
                    self.in_case_title = False

            if self.in_case_status and tag == "span":
                current_classes = (
                    self.active_classes[-1]
                    if self.active_classes
                    else set()
                )

                if "boble" in current_classes:
                    self.in_case_status = False

            if (
                self.in_form_group
                and tag in {"label", "h3"}
            ):
                self.in_label = False

            if self.in_form_group:
                self.form_group_depth -= 1

                if self.form_group_depth == 0:
                    self.finish_form_group()

            if self.active_tags:
                self.active_tags.pop()

            if self.active_classes:
                self.active_classes.pop()

        def finish_form_group(self) -> None:
            label = self.normalize_text(
                self.current_label_parts
            ).rstrip(":").strip()

            group_text = self.normalize_text(
                self.current_group_text_parts
            )

            value = group_text

            if label:
                if value.startswith(f"{label}:"):
                    value = value[
                        len(label) + 1:
                    ].strip()
                elif value.startswith(label):
                    value = value[
                        len(label):
                    ].strip()

                if label not in self.fields:
                    self.fields[label] = value

            self.in_form_group = False
            self.in_label = False
            self.current_label_parts = []
            self.current_group_text_parts = []
            self.form_group_depth = 0

    parser = CaseDetailsParser()

    try:
        parser.feed(response_text)
        parser.close()
    except Exception as error:
        raise RuntimeError(
            "HTML-svaret fra Acadre kunne ikke parses."
        ) from error

    page_title = parser.normalize_text(
        parser.page_title_parts
    )

    case_title = parser.normalize_text(
        parser.case_title_parts
    )

    case_status = parser.normalize_text(
        parser.case_status_parts
    )

    fields = parser.fields

    if case_status:
        fields["Sagsstatus"] = case_status

    if not case_title:
        raise RuntimeError(
            "Acadre returnerede HTML, men sagstitlen "
            "kunne ikke findes."
        )

    if not fields:
        raise RuntimeError(
            "Acadre returnerede HTML, men der blev ikke "
            "fundet genkendelige sagsfelter."
        )

    expected_field_names = (
        "Sagsnummer",
        "Sagstype",
        "Ejendomsnummer",
        "Matrikelnummer",
        "Sagsindhold",
        "Sagsansvarlig",
    )

    missing_expected_fields = [
        field_name
        for field_name in expected_field_names
        if field_name not in fields
    ]

    print()
    print("=" * 60)
    print("ACADRE-SAGEN BLEV HENTET VIA GET")
    print("=" * 60)
    print(f"Case ID: {normalized_case_id}")
    print(f"Titel: {case_title}")
    print(f"Sagsstatus: {case_status}")
    print(f"Antal fundne felter: {len(fields)}")

    if missing_expected_fields:
        print(
            "Forventede felter, der ikke blev fundet: "
            f"{missing_expected_fields}"
        )

    result = {
        "case_id": normalized_case_id,
        "request_url": request_url,
        "http_status": response.status,
        "content_type": content_type,
        "page_title": page_title,
        "title": case_title,
        "case_status": case_status,
        "fields": fields,
        "missing_expected_fields": (
            missing_expected_fields
        ),
    }

    print(
        f"Returnerer resultat med nøgler: "
        f"{list(result.keys())}"
    )

    return result


# ============================================================
# SLUT: get_case_details_by_id
# ============================================================

async def find_and_open_case(
    page: Page,
    case_number: str,
    case_type: str = "",
    responsible_unit: str = "",
    page_size: int = 50,
    timeout_ms: int = 120_000,
) -> dict[str, Any]:
    """
    Finder en Acadre-sag ud fra sagsnummeret og åbner sagen direkte.

    Funktionen søger via den eksisterende case_search(), finder et
    entydigt resultat, udtrækker caseId og åbner sagen via den direkte
    Details-URL.

    Returns:
        Dictionary med case_number, case_id, case_url og item.
    """
    if not isinstance(case_number, str) or not case_number.strip():
        raise ValueError(
            "case_number skal være en tekststreng med et sagsnummer."
        )

    if page_size < 1:
        raise ValueError("page_size skal være mindst 1.")

    if timeout_ms < 1:
        raise ValueError("timeout_ms skal være mindst 1.")

    normalized_case_number = case_number.strip()

    search_result = await case_search(
        page=page,
        filter_key=normalized_case_number,
        page_size=page_size,
        case_type=case_type,
        responsible_unit=responsible_unit,
        start_page_index=0,
    )

    items = search_result["items"]

    if not items:
        raise LookupError(
            f"Ingen Acadre-sag blev fundet for sagsnummeret "
            f"'{normalized_case_number}'."
        )

    exact_matches = _find_exact_case_matches(
        items=items,
        case_number=normalized_case_number,
    )

    if len(exact_matches) == 1:
        case_item = exact_matches[0]
    elif len(items) == 1:
        case_item = items[0]
    elif not exact_matches:
        raise LookupError(
            f"Acadre returnerede {len(items)} resultater for "
            f"sagsnummeret '{normalized_case_number}', men ingen "
            "kunne vælges entydigt."
        )
    else:
        raise LookupError(
            f"Acadre returnerede {len(exact_matches)} resultater, "
            f"som indeholder sagsnummeret '{normalized_case_number}'."
        )

    case_id = _extract_case_id(case_item)

    if case_id is None:
        raise RuntimeError(
            f"Sagen '{normalized_case_number}' blev fundet, men "
            "resultatet indeholder ikke et genkendeligt caseId. "
            f"Tilgængelige felter: {list(case_item.keys())}"
        )

    case_url = (
        f"{ACADRE_CASE_DETAILS_URL}"
        f"?caseId={quote(str(case_id), safe='')}"
    )

    try:
        response = await page.goto(
            case_url,
            wait_until="domcontentloaded",
            timeout=timeout_ms,
        )
    except Exception as error:
        raise RuntimeError(
            f"Sagen '{normalized_case_number}' med caseId "
            f"'{case_id}' kunne ikke åbnes via '{case_url}'."
        ) from error

    if response is not None and not response.ok:
        raise RuntimeError(
            f"Acadre returnerede HTTP-status {response.status}, "
            f"da sagen '{normalized_case_number}' blev åbnet."
        )

    try:
        await page.wait_for_load_state(
            "networkidle",
            timeout=30_000,
        )
    except Exception:
        print(
            "Sagen blev ikke networkidle inden 30 sekunder. "
            "Fortsætter, fordi DOM'en blev indlæst."
        )

    return {
        "case_number": normalized_case_number,
        "case_id": case_id,
        "case_url": page.url,
        "item": case_item,
    }


def _find_exact_case_matches(
    items: list[dict[str, Any]],
    case_number: str,
) -> list[dict[str, Any]]:
    """Finder resultater, der indeholder det præcise sagsnummer."""
    expected_value = case_number.strip().casefold()

    return [
        item
        for item in items
        if isinstance(item, dict)
        and _item_contains_exact_value(
            value=item,
            expected_value=expected_value,
        )
    ]


def _item_contains_exact_value(
    value: Any,
    expected_value: str,
) -> bool:
    """Leder rekursivt efter en præcis værdi i et API-resultat."""
    if isinstance(value, dict):
        return any(
            _item_contains_exact_value(
                value=nested_value,
                expected_value=expected_value,
            )
            for nested_value in value.values()
        )

    if isinstance(value, list):
        return any(
            _item_contains_exact_value(
                value=list_item,
                expected_value=expected_value,
            )
            for list_item in value
        )

    if value is None or isinstance(value, bool):
        return False

    if isinstance(value, (str, int, float)):
        return str(value).strip().casefold() == expected_value

    return False


def _extract_case_id(
    item: dict[str, Any],
) -> str | int | None:
    """
    Finder caseId i et Acadre-søgeresultat.

    Acadre returnerer normalt sagens interne ID i top-level-feltet
    "Id". Funktionen understøtter desuden eksplicitte varianter som
    "caseId", "case_id" og "case-id" samt indlejrede dictionaries.

    Returns:
        Sagens interne ID som tekst eller heltal.

        Returnerer None, hvis der ikke findes et gyldigt ID.
    """
    if not isinstance(item, dict):
        return None

    explicit_case_id_fields = {
        "caseid",
        "case_id",
        "case-id",
    }

    for key, value in item.items():
        normalized_key = str(key).strip().casefold()

        if normalized_key in explicit_case_id_fields:
            if isinstance(value, bool):
                continue

            if isinstance(value, (str, int)):
                normalized_value = str(value).strip()

                if normalized_value:
                    return value

    top_level_id = item.get("Id")

    if not isinstance(top_level_id, bool):
        if isinstance(top_level_id, (str, int)):
            normalized_top_level_id = str(top_level_id).strip()

            if normalized_top_level_id:
                return top_level_id

    for value in item.values():
        if isinstance(value, dict):
            nested_case_id = _extract_case_id(value)

            if nested_case_id is not None:
                return nested_case_id

        elif isinstance(value, list):
            for list_item in value:
                if not isinstance(list_item, dict):
                    continue

                nested_case_id = _extract_case_id(list_item)

                if nested_case_id is not None:
                    return nested_case_id

    return None

    # ============================================================
# START: create_case_via_api
# ============================================================
async def create_case_via_api(
    page: Page,
    title: str,
    case_type: str,
    note: str,
    case_content: str,
    case_date: str,
    subject_code: str,
    facet_code: str,
    responsible_employee_id: str | int,
    responsible_unit_id: str | int,
    *,
    case_status: str = "B",
    public_access_value: str = "3",
    principle_case: bool = False,
    retention_code: str = "B",
    deletion_code: str = "P1825D",
    public_access_case: bool = False,
    timeout_ms: int = 120_000,
) -> dict[str, Any]:
    """
    Opretter en Acadre-sag via HTTP.

    Flow:
        1. GET Case/Create.
        2. Læs den aktuelle entityProfileInstanceId.
        3. Genbrug formularens skjulte felter.
        4. Indsæt de ønskede sagsværdier.
        5. POST Case/Create.
        6. Hent caseId fra Location-headeren.

    Browserfanen navigeres ikke. Den eksisterende Acadre-session
    genbruges via page.context.request.

    Returnerer eksempelvis:
        {
            "case_id": "762665",
            "case_url": (
                "https://esdhwebfront.intern.udcit.dk"
                "/Frontend/CM/Case/Details?caseId=762665"
            ),
            "entity_profile_instance_id": (
                "b05457d453dc439c8cb24146e6311821"
            ),
            "http_status": 302,
        }
    """
    from html.parser import HTMLParser
    from urllib.parse import parse_qs, urljoin, urlparse

    if page is None:
        raise ValueError("page skal angives.")

    if page.is_closed():
        raise RuntimeError(
            "Playwright-siden er lukket. "
            "Acadre-sagen kan derfor ikke oprettes."
        )

    if timeout_ms < 1:
        raise ValueError(
            "timeout_ms skal være mindst 1."
        )

    required_values = {
        "title": title,
        "case_type": case_type,
        "case_content": case_content,
        "case_date": case_date,
        "subject_code": subject_code,
        "facet_code": facet_code,
        "responsible_employee_id": responsible_employee_id,
        "responsible_unit_id": responsible_unit_id,
    }

    normalized_values: dict[str, str] = {}

    for field_name, field_value in required_values.items():
        if isinstance(field_value, bool):
            raise ValueError(
                f"{field_name} må ikke være en bool-værdi."
            )

        normalized_value = str(field_value).strip()

        if not normalized_value:
            raise ValueError(
                f"{field_name} skal udfyldes."
            )

        normalized_values[field_name] = normalized_value

    if not isinstance(note, str):
        raise TypeError("note skal være tekst.")

    class AcadreCreateFormParser(HTMLParser):
        """
        Læser formularens action og alle inputfelter med name.

        Den medtager især de skjulte felter, som Acadre selv har
        genereret i GET-svaret.
        """

        def __init__(self) -> None:
            super().__init__()
            self.form_action = ""
            self.form_depth = 0
            self.in_create_form = False
            self.fields: dict[str, str] = {}

        def handle_starttag(
            self,
            tag: str,
            attrs: list[tuple[str, str | None]],
        ) -> None:
            attributes = dict(attrs)

            if tag.lower() == "form":
                action = str(
                    attributes.get("action") or ""
                ).strip()

                if "/Frontend/CM/Case/Create" in action:
                    self.in_create_form = True
                    self.form_depth = 1
                    self.form_action = action
                elif self.in_create_form:
                    self.form_depth += 1

                return

            if not self.in_create_form:
                return

            if tag.lower() != "input":
                return

            field_name = str(
                attributes.get("name") or ""
            ).strip()

            if not field_name:
                return

            field_type = str(
                attributes.get("type") or "text"
            ).strip().lower()

            # En checkbox/radioknap uden checked bliver normalt ikke
            # sendt af browseren.
            if field_type in {"checkbox", "radio"}:
                if "checked" not in attributes:
                    return

            field_value = str(
                attributes.get("value") or ""
            )

            self.fields[field_name] = field_value

        def handle_endtag(self, tag: str) -> None:
            if tag.lower() != "form":
                return

            if not self.in_create_form:
                return

            self.form_depth -= 1

            if self.form_depth <= 0:
                self.in_create_form = False
                self.form_depth = 0

    base_url = ACADRE_BASE_URL
    create_page_url = (
        f"{base_url}/Frontend/CM/Case/Create"
    )

    # --------------------------------------------------------
    # TRIN 1: Hent en frisk Acadre-formular
    # --------------------------------------------------------
    create_page_response = await page.context.request.get(
        create_page_url,
        timeout=timeout_ms,
    )

    if not create_page_response.ok:
        response_text = await create_page_response.text()

        raise RuntimeError(
            "Acadre-formularen kunne ikke hentes.\n"
            f"HTTP-status: {create_page_response.status}\n"
            f"URL: {create_page_url}\n"
            f"Svar:\n{response_text[:3_000]}"
        )

    create_page_html = await create_page_response.text()

    parser = AcadreCreateFormParser()
    parser.feed(create_page_html)

    form_data = dict(parser.fields)

    entity_profile_instance_id = str(
        form_data.get(
            "entityProfileInstanceId",
            "",
        )
    ).strip()

    if not entity_profile_instance_id:
        raise RuntimeError(
            "GET Case/Create returnerede ikke "
            "entityProfileInstanceId.\n"
            "Acadres HTML-formular har muligvis ændret sig."
        )

    positioning_profile_id = str(
        form_data.get(
            "positioningEntityProfileInstanceId",
            "",
        )
    ).strip()

    if (
        positioning_profile_id
        and positioning_profile_id
        != entity_profile_instance_id
    ):
        raise RuntimeError(
            "Acadre returnerede forskellige profil-ID'er.\n"
            "entityProfileInstanceId: "
            f"{entity_profile_instance_id}\n"
            "positioningEntityProfileInstanceId: "
            f"{positioning_profile_id}"
        )

    def profile_field(field_id: str) -> str:
        return (
            f"profile_{entity_profile_instance_id}"
            f"_field_{field_id}"
        )

    # --------------------------------------------------------
    # TRIN 2: Overskriv/formér de ønskede sagsfelter
    # --------------------------------------------------------
    form_data.update(
        {
            "entityProfileInstanceId": (
                entity_profile_instance_id
            ),
            "positioningEntityProfileInstanceId": (
                entity_profile_instance_id
            ),
            "refresh": "false",

            # Sagsstatus
            profile_field(
                "1de21e9e9a06480f845d3aaed2dfa078"
            ): case_status.strip(),

            # Titel
            profile_field(
                "ca88abe83c46415ca6586127a2c252f7"
            ): normalized_values["title"],

            # Sagstype
            profile_field(
                "821439535b1c400a9ea2d572363257ab"
            ): normalized_values["case_type"],

            # Bemærkning
            profile_field(
                "99a116a85a8642e1a3c083de0ec57342"
            ): note.strip(),

            # Sagsindhold
            profile_field(
                "ee1cc61d0bdb48459ecb9b371614c256"
            ): normalized_values["case_content"],

            # Sagsdato
            profile_field(
                "1e9dce31c21c4d4bb85a627520075fa9"
            ): normalized_values["case_date"],

            # Emne
            profile_field(
                "8f82f00aa13d4dedba31fcae4d6ced67"
            ): (
                '[{"principleId":"KL Koder",'
                f'"categoryId":'
                f'"{normalized_values["subject_code"]}"'
                "}]"
            ),

            # Facet
            profile_field(
                "eecf954b9e654d5395c9c5e0c82e3945"
            ): (
                '[{"principleId":"Facetter",'
                f'"categoryId":'
                f'"{normalized_values["facet_code"]}"'
                "}]"
            ),

            # Aktindsigt
            profile_field(
                "f6832745b50f4a82bb1bbfd7be0feab0"
            ): public_access_value.strip(),

            # Principsag
            profile_field(
                "ed962f6479044f658a642bfb78a87eda"
            ): str(principle_case).lower(),

            # Sagsansvarlig
            profile_field(
                "2441e634a72144b081e5fc3af2342a7f"
            ): normalized_values[
                "responsible_employee_id"
            ],

            # Sagsansvarlig enhed
            profile_field(
                "0eee4063baf3412cb7a10a3890c58bb8"
            ): normalized_values[
                "responsible_unit_id"
            ],

            # Bekræftelsesfelter
            "shouldShowAttachMultiCaseConfirmation": (
                "False"
            ),
            "shouldShowCreateMultiCaseConfirmation": (
                "False"
            ),
            (
                "shouldShowCreateMultiCaseConfirmation"
                "WithPartyWarning"
            ): "False",

            # Kassationskode
            profile_field(
                "00217b9c8bd347c8b76299d453796b9c"
            ): retention_code.strip(),

            # Slettekode
            profile_field(
                "3e4da631f8f74b709b39933b170f859f"
            ): deletion_code.strip(),

            # Aktindsigtssag
            profile_field(
                "81cb80f253ed43b88d257bbe02a94edd"
            ): str(public_access_case).lower(),
        }
    )

    # Formularens action er den bedste POST-adresse, fordi Acadre
    # selv leverer cancelUrl og eventuelle øvrige query-parametre.
    if parser.form_action:
        post_url = urljoin(
            create_page_url,
            parser.form_action,
        )
    else:
        post_url = create_page_url

    # --------------------------------------------------------
    # TRIN 3: Opret sagen
    # --------------------------------------------------------
    create_response = await page.context.request.post(
        post_url,
        form=form_data,
        headers={
            "Referer": create_page_url,
            "Origin": base_url,
        },
        max_redirects=0,
        timeout=timeout_ms,
    )

    location = str(
        create_response.headers.get(
            "location",
            "",
        )
        or ""
    ).strip()

    if create_response.status not in {
        301,
        302,
        303,
        307,
        308,
    }:
        response_text = await create_response.text()

        raise RuntimeError(
            "Acadre returnerede ikke et redirect efter "
            "sagsoprettelsen.\n"
            f"HTTP-status: {create_response.status}\n"
            f"POST URL: {post_url}\n"
            "Anvendt entityProfileInstanceId: "
            f"{entity_profile_instance_id}\n"
            f"Svar fra Acadre:\n{response_text[:5_000]}"
        )

    if not location:
        raise RuntimeError(
            "Acadre returnerede et redirect uden en "
            "Location-header.\n"
            f"HTTP-status: {create_response.status}"
        )

    case_url = urljoin(
        base_url,
        location,
    )

    parsed_case_url = urlparse(case_url)

    case_ids = parse_qs(
        parsed_case_url.query
    ).get("caseId", [])

    if not case_ids:
        raise RuntimeError(
            "Sagen ser ud til at være oprettet, men redirectet "
            "indeholder ikke caseId.\n"
            f"Location: {location}"
        )

    case_id = str(case_ids[0]).strip()

    if not case_id:
        raise RuntimeError(
            "Acadre returnerede et tomt caseId.\n"
            f"Location: {location}"
        )

    return {
        "case_id": case_id,
        "case_url": case_url,
        "redirect_location": location,
        "entity_profile_instance_id": (
            entity_profile_instance_id
        ),
        "http_status": create_response.status,
    }


# ============================================================
# SLUT: create_case_via_api
# ============================================================

# ============================================================
# START: get_user_by_display_name
# ============================================================
async def get_user_by_display_name(
    page: Page,
    display_name: str,
    *,
    timeout_ms: int = 120_000,
) -> dict[str, Any]:
    """
    Slår en bruger op via Acadres GetUserByDisplayName.

    Genbruger den eksisterende Acadre-session.
    Opretter ikke en browser og ændrer ikke nogen sag.

    Returnerer Acadres oprindelige JSON-format:
        {
            "id": <brugerens ID>,
            "departmentId": <afdelingens ID>,
            "departmentName": "<afdelingens navn>",
        }
    """
    import logging

    logger = logging.getLogger(__name__)

    if not isinstance(display_name, str):
        raise TypeError("display_name skal være tekst.")

    normalized_display_name = display_name.strip()

    if not normalized_display_name:
        raise ValueError("display_name må ikke være tomt.")

    if (
        isinstance(timeout_ms, bool)
        or not isinstance(timeout_ms, int)
        or timeout_ms <= 0
    ):
        raise ValueError("timeout_ms skal være et positivt heltal.")

    if page.is_closed():
        raise RuntimeError("Acadre-siden er lukket.")

    form_data = {
        "IncludeUnroledUsers": "false",
        "IncludeInactiveUsers": "false",
        "AreDynamicOperatorsSupported": "false",
        "SupportedEntityTypes[]": "0",
        "displayName": normalized_display_name,
    }

    logger.info(
        "Slår Acadre-bruger op: %s",
        normalized_display_name,
    )

    response = await page.context.request.post(
        f"{ACADRE_BASE_URL}/Frontend/CM/User/GetUserByDisplayName",
        form=form_data,
        headers={
            "Accept": "application/json",
            "X-Requested-With": "XMLHttpRequest",
            "Origin": ACADRE_BASE_URL,
            "Referer": f"{ACADRE_BASE_URL}/Frontend/CM/",
        },
        max_redirects=0,
        timeout=timeout_ms,
        fail_on_status_code=False,
    )

    try:
        logger.info(
            "HTTP-status fra brugeropslag: %s",
            response.status,
        )

        if not response.ok:
            raise RuntimeError(
                "Acadre-brugeropslaget fejlede. "
                f"HTTP-status: {response.status}."
            )

        try:
            result = await response.json()
        except ValueError as error:
            raise RuntimeError(
                "Acadre-brugeropslaget returnerede ikke gyldig JSON."
            ) from error

        if not isinstance(result, dict):
            raise RuntimeError(
                "Forventede et JSON-objekt fra Acadre."
            )

        user_id = result.get("id")

        if (
            isinstance(user_id, bool)
            or not isinstance(user_id, (int, str))
            or not str(user_id).isdigit()
            or int(user_id) <= 0
        ):
            raise RuntimeError(
                "Acadre returnerede ikke et gyldigt bruger-ID "
                f"for {normalized_display_name!r}."
            )

        for key in ("departmentId", "departmentName"):
            if key not in result:
                raise RuntimeError(
                    f"Acadre-svaret mangler feltet {key!r}."
                )

        return result

    finally:
        await response.dispose()


# ============================================================
# SLUT: get_user_by_display_name
# ============================================================


# ============================================================
# START: search_department
# ============================================================
#man skal selv angive wildcard, functionen gør det IKKE selv ved inputtet.
async def search_department(
    page: Page,
    filter_key: str,
    *,
    is_admin_units_for_case_creating: bool = False,
    timeout_ms: int = 120_000,
) -> dict[str, Any]:
    """
    Søger efter administrative enheder i Acadre.

    Eksempel:
        filter_key="*teknik*"

    Søgeteksten sendes uændret efter fjernelse af indledende
    og afsluttende mellemrum. Wildcards tilføjes ikke automatisk.

    Genbruger den eksisterende Acadre-session.
    Browserfanen navigeres ikke, og ingen sager ændres.

    Returnerer:
        {
            "filter_key": "*teknik*",
            "items": [
                {
                    "id": "203",
                    "name": "Teknik og Klima",
                },
                ...
            ],
            "total_count": 8,
            "found_items_more_than_limit": False,
        }

    Bemærk:
        items indeholder de afdelinger, serveren returnerer.

        Hvis found_items_more_than_limit er True, er resultatet
        begrænset. Funktionen foretager ikke automatisk paginering,
        da et pagineringsformat ikke er dokumenteret i requestet.

        Funktionen vælger aldrig automatisk én afdeling.
    """
    import logging

    logger = logging.getLogger(__name__)

    # --------------------------------------------------------
    # VALIDÉR INPUT
    # --------------------------------------------------------
    if not isinstance(filter_key, str):
        raise TypeError(
            "filter_key skal være tekst."
        )

    normalized_filter_key = filter_key.strip()

    if not normalized_filter_key:
        raise ValueError(
            "filter_key må ikke være tom."
        )

    if not isinstance(
        is_admin_units_for_case_creating,
        bool,
    ):
        raise TypeError(
            "is_admin_units_for_case_creating "
            "skal være True eller False."
        )

    if (
        isinstance(timeout_ms, bool)
        or not isinstance(timeout_ms, int)
        or timeout_ms <= 0
    ):
        raise ValueError(
            "timeout_ms skal være et positivt heltal."
        )

    if page.is_closed():
        raise RuntimeError(
            "Acadre-siden er lukket."
        )

    # --------------------------------------------------------
    # BYG REQUEST
    # --------------------------------------------------------
    endpoint = (
        f"{ACADRE_BASE_URL}"
        "/Frontend/CM/AdminUnit/GetGridContextData"
    )

    payload = {
        "Identifier": "LookupAdminUnits",
        "SortingColumns": [
            {
                "ColumnKey": "admin-unit-name",
                "Direction": "asc",
            }
        ],
        "FilterKey": normalized_filter_key,

        # Sendes som tekst, præcis som i det observerede request.
        "IsAdminUnitsForCaseCreating": (
            "true"
            if is_admin_units_for_case_creating
            else "false"
        ),
    }

    logger.info(
        "Søger efter Acadre-afdelinger med filter %r.",
        normalized_filter_key,
    )

    response = await page.context.request.post(
        endpoint,
        headers={
            "Accept": "application/json",
            "Content-Type": "application/json; charset=UTF-8",
            "X-Requested-With": "XMLHttpRequest",
            "Origin": ACADRE_BASE_URL,
            "Referer": (
                f"{ACADRE_BASE_URL}/Frontend/CM/"
            ),
        },
        data=payload,
        max_redirects=0,
        timeout=timeout_ms,
        fail_on_status_code=False,
    )

    try:
        # ----------------------------------------------------
        # VALIDÉR HTTP OG JSON
        # ----------------------------------------------------
        logger.info(
            "HTTP-status fra afdelingssøgning: %s.",
            response.status,
        )

        if not response.ok:
            raise RuntimeError(
                "Acadre-afdelingssøgningen fejlede.\n"
                f"HTTP-status: {response.status}\n"
                f"Søgefilter: {normalized_filter_key!r}"
            )

        try:
            response_data = await response.json()
        except ValueError as error:
            raise RuntimeError(
                "Acadre-afdelingssøgningen returnerede "
                "ikke gyldig JSON."
            ) from error

        if not isinstance(response_data, dict):
            raise RuntimeError(
                "Forventede et JSON-objekt fra "
                "Acadre-afdelingssøgningen."
            )

        raw_items = response_data.get("Items")

        if not isinstance(raw_items, list):
            raise RuntimeError(
                "Acadre-svaret mangler en gyldig Items-liste."
            )

        total_count = response_data.get("TotalCount")

        if (
            isinstance(total_count, bool)
            or not isinstance(total_count, int)
            or total_count < 0
        ):
            raise RuntimeError(
                "Acadre-svaret indeholder ikke "
                "et gyldigt TotalCount."
            )

        found_items_more_than_limit = response_data.get(
            "FoundItemsMoreThanLimit"
        )

        if not isinstance(
            found_items_more_than_limit,
            bool,
        ):
            raise RuntimeError(
                "Acadre-svaret indeholder ikke et gyldigt "
                "FoundItemsMoreThanLimit."
            )

        # ----------------------------------------------------
        # UDLÆS AFDELINGS-ID OG NAVN
        # ----------------------------------------------------
        items: list[dict[str, str]] = []

        for raw_item in raw_items:
            if not isinstance(raw_item, dict):
                raise RuntimeError(
                    "Items indeholder et ugyldigt element."
                )

            raw_id = raw_item.get("Id")

            if (
                isinstance(raw_id, bool)
                or not isinstance(raw_id, (str, int))
            ):
                raise RuntimeError(
                    "En afdeling mangler et gyldigt Id."
                )

            department_id = str(raw_id).strip()

            if (
                not department_id.isdigit()
                or int(department_id) <= 0
            ):
                raise RuntimeError(
                    "Acadre returnerede et ugyldigt "
                    f"afdelings-ID: {raw_id!r}."
                )

            values = raw_item.get("Values")

            if not isinstance(values, list):
                raise RuntimeError(
                    "En afdeling mangler en gyldig "
                    f"Values-liste. ID: {department_id}"
                )

            name_fields = [
                value
                for value in values
                if (
                    isinstance(value, dict)
                    and value.get("Key") == "admin-unit-name"
                )
            ]

            if len(name_fields) != 1:
                raise RuntimeError(
                    "Forventede præcis ét admin-unit-name "
                    f"for afdeling {department_id}."
                )

            raw_name = name_fields[0].get("Value")

            if (
                not isinstance(raw_name, str)
                or not raw_name.strip()
            ):
                raise RuntimeError(
                    "Acadre returnerede et tomt eller "
                    "ugyldigt afdelingsnavn for "
                    f"ID {department_id}."
                )

            items.append(
                {
                    "id": department_id,
                    "name": raw_name.strip(),
                }
            )

        if found_items_more_than_limit:
            logger.warning(
                "Acadre har begrænset resultatet for %r. "
                "Brug et mere præcist søgefilter.",
                normalized_filter_key,
            )

        logger.info(
            "Afdelingssøgningen er gennemført. "
            "Serverens TotalCount: %s.",
            total_count,
        )

        return {
            "filter_key": normalized_filter_key,
            "items": items,
            "total_count": total_count,
            "found_items_more_than_limit": (
                found_items_more_than_limit
            ),
        }

    finally:
        await response.dispose()


# ============================================================
# SLUT: search_department
# ============================================================

# ============================================================
# START: change_case_status
# ============================================================

async def change_case_status(
    page: Page,
    case_id: str | int,
    status: str,
    timeout_ms: int = 120_000,
) -> dict[str, Any]:
    """
    Ændrer sagsstatus via Acadres Edit- og batch-API.

    Understøtter aflæsning af status fra både
    redigeringsformularen og sagens statusboble.

    Hvis sagen allerede har den ønskede status,
    foretages ingen ny statusændring.
    """

    import asyncio
    import logging
    import time

    from html.parser import HTMLParser
    from urllib.parse import (
        parse_qs,
        urljoin,
        urlparse,
        urlencode,
    )

    logger = logging.getLogger(__name__)

    status_values = {
        "A": "A - Afsluttet",
        "B": "B - Under behandling",
        "P": "P - Passiv",
        "S": "S - Periodeskiftet",
    }

    normalized_case_id = str(case_id).strip()
    normalized_status = str(status).strip().upper()

    if not normalized_case_id.isdigit():
        raise ValueError("case_id skal være numerisk.")

    if normalized_status not in status_values:
        raise ValueError("status skal være A, B, P eller S.")

    if timeout_ms <= 0:
        raise ValueError("timeout_ms skal være større end 0.")

    if page.is_closed():
        raise RuntimeError("Acadre-siden er lukket.")

    edit_url = (
        f"{ACADRE_BASE_URL}/Frontend/CM/Case/Edit"
        f"?caseId={normalized_case_id}"
    )

    case_url = (
        f"{ACADRE_BASE_URL}/Frontend/CM/Case/Details"
        f"?caseId={normalized_case_id}"
    )

    status_api_url = (
        f"{ACADRE_BASE_URL}/Frontend/CM/Case/GetChangeCaseStatus"
    )

    # ========================================================
    # HTML-PARSER: REDIGERINGSFORMULAR
    # ========================================================

    class AcadreEditFormParser(HTMLParser):

        def __init__(self):

            super().__init__(convert_charrefs=True)

            self.in_edit_form = False
            self.form_action = ""
            self.fields = []

            self.select_name = None
            self.select_options = []
            self.select_multiple = False

            self.textarea_name = None
            self.textarea_parts = []

        def handle_starttag(self, tag, attrs):

            attributes = dict(attrs)
            tag = tag.lower()

            if tag == "form":

                action = str(
                    attributes.get("action") or ""
                )

                if "/Frontend/CM/Case/Edit" in action:

                    self.in_edit_form = True
                    self.form_action = action

                return

            if (
                not self.in_edit_form
                or "disabled" in attributes
            ):
                return

            name = attributes.get("name")

            if tag == "input":

                if not name:
                    return

                field_type = str(
                    attributes.get("type") or "text"
                ).lower()

                if field_type in {
                    "submit",
                    "button",
                    "reset",
                    "image",
                    "file",
                }:
                    return

                if (
                    field_type in {"checkbox", "radio"}
                    and "checked" not in attributes
                ):
                    return

                default_value = (
                    "on"
                    if field_type in {"checkbox", "radio"}
                    else ""
                )

                self.fields.append(
                    (
                        name,
                        attributes.get(
                            "value",
                            default_value,
                        ) or "",
                    )
                )

            elif tag == "select":

                self.select_name = name
                self.select_options = []

                self.select_multiple = (
                    "multiple" in attributes
                )

            elif tag == "option" and self.select_name:

                if "value" not in attributes:

                    raise RuntimeError(
                        "Dropdown indeholder en option "
                        "uden eksplicit value."
                    )

                self.select_options.append(
                    (
                        attributes.get("value") or "",
                        "selected" in attributes,
                    )
                )

            elif tag == "textarea" and name:

                self.textarea_name = name
                self.textarea_parts = []

        def handle_data(self, data):

            if self.textarea_name:

                self.textarea_parts.append(data)

        def handle_endtag(self, tag):

            tag = tag.lower()

            if tag == "select":

                if self.select_name:

                    selected = [
                        value
                        for value, is_selected
                        in self.select_options
                        if is_selected
                    ]

                    if (
                        not selected
                        and self.select_options
                        and not self.select_multiple
                    ):

                        selected = [
                            self.select_options[0][0]
                        ]

                    for value in selected:

                        self.fields.append(
                            (
                                self.select_name,
                                value,
                            )
                        )

                self.select_name = None
                self.select_options = []
                self.select_multiple = False

            elif tag == "textarea":

                if self.textarea_name:

                    self.fields.append(
                        (
                            self.textarea_name,
                            "".join(self.textarea_parts),
                        )
                    )

                self.textarea_name = None
                self.textarea_parts = []

            elif tag == "form":

                self.in_edit_form = False

    # ========================================================
    # NYT: HTML-PARSER TIL STATUSBOBLE
    # ========================================================

    class AcadreStatusBubbleParser(HTMLParser):
        """
        Aflæser status fra eksempelvis:

        <span class="boble lg ">A</span>
        """

        def __init__(self):

            super().__init__(convert_charrefs=True)

            self.in_status_bubble = False
            self.status_parts = []
            self.statuses = []

        def handle_starttag(self, tag, attrs):

            attributes = dict(attrs)

            if tag.lower() != "span":
                return

            classes = set(
                str(
                    attributes.get("class") or ""
                ).split()
            )

            if {"boble", "lg"}.issubset(classes):

                self.in_status_bubble = True
                self.status_parts = []

        def handle_data(self, data):

            if self.in_status_bubble:

                self.status_parts.append(data)

        def handle_endtag(self, tag):

            if (
                tag.lower() == "span"
                and self.in_status_bubble
            ):

                value = (
                    "".join(self.status_parts)
                    .strip()
                    .upper()
                )

                if value in status_values:

                    self.statuses.append(value)

                self.in_status_bubble = False
                self.status_parts = []

    # ========================================================
    # NYT: AFLÆS STATUS FRA HTML
    # ========================================================

    def extract_status_bubble(
        html: str,
    ) -> str | None:

        parser = AcadreStatusBubbleParser()

        parser.feed(html)
        parser.close()

        statuses = set(parser.statuses)

        if len(statuses) == 1:

            actual_status = next(iter(statuses))

            logger.info(
                "Sagsstatus aflæst fra statusboble: %s.",
                actual_status,
            )

            return actual_status

        if len(statuses) > 1:

            logger.warning(
                "Flere forskellige statusbobler fundet: %s.",
                sorted(statuses),
            )

        return None

    # ========================================================
    # NYT: HENT STATUS FRA SAGENS DETALJESIDE
    # ========================================================

    async def get_case_details_status() -> str | None:

        logger.info(
            "Henter Acadre-detaljeside for caseId=%s.",
            normalized_case_id,
        )

        response = await page.context.request.get(
            case_url,
            headers={
                "Accept": "text/html,application/xhtml+xml",
            },
            timeout=timeout_ms,
        )

        try:

            logger.info(
                "Detaljesidens HTTP-status: %s.",
                response.status,
            )

            logger.info(
                "Detaljesidens URL: %s.",
                response.url,
            )

            if not response.ok:

                return None

            parsed_url = urlparse(response.url)
            expected_url = urlparse(case_url)

            if (
                parsed_url.scheme != expected_url.scheme
                or parsed_url.netloc != expected_url.netloc
                or parsed_url.path != expected_url.path
                or parse_qs(parsed_url.query).get("caseId")
                != [normalized_case_id]
            ):

                logger.warning(
                    "Acadre returnerede ikke den forventede "
                    "sagsdetaljeside."
                )

                return None

            html = await response.text()

            return extract_status_bubble(html)

        finally:

            await response.dispose()

    # ========================================================
    # TRIN 1: KONTROLLÉR EKSISTERENDE STATUS
    # ========================================================

    current_status = await get_case_details_status()

    logger.info(
        "Sagens aktuelle status fra detaljesiden: %r.",
        current_status,
    )

    if current_status == normalized_status:

        logger.info(
            "Sagen har allerede den ønskede status: %s. "
            "Ingen statusændring nødvendig.",
            normalized_status,
        )

        return {
            "case_id": normalized_case_id,
            "old_status": current_status,
            "status": normalized_status,
            "status_display_name": status_values[
                normalized_status
            ],
            "case_url": case_url,
            "batch_id": None,
            "success": True,
            "already_correct": True,
        }

    # ========================================================
    # TRIN 2: HENT EKSISTERENDE REDIGERINGSFORMULAR
    # ========================================================

    logger.info(
        "Henter Acadre-redigeringsformular for caseId=%s.",
        normalized_case_id,
    )

    response = await page.context.request.get(
        edit_url,
        headers={
            "Accept": "text/html,application/xhtml+xml",
            "Referer": case_url,
        },
        timeout=timeout_ms,
    )

    try:

        if not response.ok:

            raise RuntimeError(
                "Kunne ikke hente Acadre-redigeringsformular. "
                f"HTTP-status: {response.status}"
            )

        edit_html = await response.text()

    finally:

        await response.dispose()

    parser = AcadreEditFormParser()

    parser.feed(edit_html)
    parser.close()

    if not parser.form_action or not parser.fields:

        raise RuntimeError(
            "Kunne ikke finde Acadres Edit-formular."
        )

    form_data = dict(parser.fields)

    profile_id = form_data.get(
        "entityProfileInstanceId",
        "",
    ).strip()

    if not profile_id:

        raise RuntimeError(
            "entityProfileInstanceId blev ikke fundet."
        )

    status_field = (
        f"profile_{profile_id}_"
        "field_1de21e9e9a06480f845d3aaed2dfa078"
    )

    if status_field not in form_data:

        raise RuntimeError(
            "Acadres sagsstatusfelt blev ikke fundet."
        )

    old_status = form_data[status_field]

    # ========================================================
    # TRIN 3: UNDLAD ÆNDRING HVIS STATUS ER KORREKT
    # ========================================================

    if old_status == normalized_status:

        logger.info(
            "Sagen har allerede den ønskede status: %s.",
            normalized_status,
        )

        return {
            "case_id": normalized_case_id,
            "old_status": old_status,
            "status": normalized_status,
            "status_display_name": status_values[
                normalized_status
            ],
            "case_url": case_url,
            "batch_id": None,
            "success": True,
            "already_correct": True,
        }

    logger.info(
        "Ændrer Acadre-sagsstatus fra %s til %s.",
        old_status,
        normalized_status,
    )

    # ========================================================
    # TRIN 4: OVERSKRIV KUN STATUS OG REFRESH
    # ========================================================

    form_payload = [
        (
            name,
            normalized_status
            if name == status_field
            else "false"
            if name == "refresh"
            else value,
        )
        for name, value in parser.fields
    ]

    post_url = urljoin(
        edit_url,
        parser.form_action,
    )

    if (
        urlparse(post_url).scheme
        != urlparse(ACADRE_BASE_URL).scheme
        or urlparse(post_url).netloc
        != urlparse(ACADRE_BASE_URL).netloc
    ):

        raise RuntimeError(
            "Edit-formularens action peger på et andet domæne."
        )

    # ========================================================
    # TRIN 5: GEM ÆNDRINGEN
    # ========================================================

    response = await page.context.request.post(
        post_url,
        data=urlencode(form_payload),
        headers={
            "Content-Type": (
                "application/x-www-form-urlencoded"
            ),
            "Origin": ACADRE_BASE_URL,
            "Referer": edit_url,
        },
        max_redirects=0,
        timeout=timeout_ms,
    )

    try:

        logger.info(
            "HTTP-status fra Edit POST: %s.",
            response.status,
        )

        if response.status not in {301, 302, 303}:

            raise RuntimeError(
                "Acadre returnerede ikke det "
                "forventede redirect. "
                f"HTTP-status: {response.status}"
            )

        location = response.headers.get(
            "location"
        )

        if not location:

            raise RuntimeError(
                "Acadre returnerede ingen Location-header."
            )

    finally:

        await response.dispose()

    # ========================================================
    # TRIN 6: FØLG REDIRECTS OG FIND BATCHID
    # ========================================================

    class AcadrePostCommitFormParser(HTMLParser):
        """
        Aflæser bekræftelsesformularen fra ShowPostCommitAction
        samt sidens bekræftelsestekst.
        """

        def __init__(self):
            super().__init__(convert_charrefs=True)

            self.in_form = False
            self.form_action = ""
            self.form_method = ""
            self.form_count = 0
            self.fields = []
            self.has_yes_button = False
            self.text_parts = []
            self.ignored_tag = None

        def handle_starttag(self, tag, attrs):

            tag = tag.lower()
            attributes = dict(attrs)

            if tag in {"script", "style", "template"}:
                self.ignored_tag = tag
                return

            if self.ignored_tag:
                return

            if tag == "form":

                action = str(
                    attributes.get("action") or ""
                )

                if (
                    urlparse(action).path
                    == "/Frontend/CM/Case/ExecutePostCommitAction"
                ):

                    self.in_form = True
                    self.form_count += 1
                    self.form_action = action

                    self.form_method = str(
                        attributes.get("method") or ""
                    ).lower()

                return

            if not self.in_form:
                return

            if "disabled" in attributes:
                return

            if tag == "input":

                name = attributes.get("name")

                field_type = str(
                    attributes.get("type") or ""
                ).lower()

                if name and field_type == "hidden":

                    self.fields.append(
                        (
                            name,
                            attributes.get("value") or "",
                        )
                    )

            elif tag == "button":

                if attributes.get("id") == "btn-yes":

                    self.has_yes_button = True

        def handle_data(self, data):

            if not self.ignored_tag:

                text = data.strip()

                if text:
                    self.text_parts.append(text)

        def handle_endtag(self, tag):

            tag = tag.lower()

            if tag == self.ignored_tag:

                self.ignored_tag = None
                return

            if tag == "form":

                self.in_form = False


    redirect_url = urljoin(
        post_url,
        location,
    )

    batch_id = None

    confirmation_sent = False

    for _ in range(10):

        parsed_url = urlparse(
            redirect_url
        )

        if (
            parsed_url.scheme
            != urlparse(ACADRE_BASE_URL).scheme
            or parsed_url.netloc
            != urlparse(ACADRE_BASE_URL).netloc
        ):

            raise RuntimeError(
                "Acadre returnerede et redirect "
                "til et andet domæne."
            )

        query = parse_qs(
            parsed_url.query
        )

        response = await page.context.request.get(
            redirect_url,
            max_redirects=0,
            timeout=timeout_ms,
        )

        try:

            # ------------------------------------------------
            # Håndter almindelige HTTP-redirects.
            # ------------------------------------------------

            if response.status in {301, 302, 303}:

                location = response.headers.get(
                    "location"
                )

                if not location:

                    raise RuntimeError(
                        "Redirect mangler Location-header."
                    )

                redirect_url = urljoin(
                    redirect_url,
                    location,
                )

                continue

            if not response.ok:

                raise RuntimeError(
                    f"Redirect fejlede: {response.status}"
                )

            # ------------------------------------------------
            # Almindelig batchoperation.
            # ------------------------------------------------

            if (
                "batchId" in query
                and "/Case/ChangeCaseStatus"
                in parsed_url.path
            ):

                batch_id = query["batchId"][0]

                break

            # ------------------------------------------------
            # Acadre har returneret sagens detaljeside.
            # ------------------------------------------------

            if "/Case/Details" in parsed_url.path:

                break

            # ------------------------------------------------
            # Bekræftelse ved afslutning af sag med
            # ulåste dokumenter eller bilag.
            # ------------------------------------------------

            if "/Case/ShowPostCommitAction" in parsed_url.path:

                if normalized_status != "A":

                    raise RuntimeError(
                        "Acadre kræver en uventet bekræftelse "
                        "ved ændring af sagsstatus."
                    )

                if confirmation_sent:

                    raise RuntimeError(
                        "Acadre kræver endnu en bekræftelse "
                        "efter afslutning af sagen."
                    )

                response_html = await response.text()

                confirmation_parser = (
                    AcadrePostCommitFormParser()
                )

                confirmation_parser.feed(
                    response_html
                )

                confirmation_parser.close()

                # --------------------------------------------
                # Kontrollér den konkrete bekræftelsesformular.
                # --------------------------------------------

                if (
                    confirmation_parser.form_count != 1
                    or not confirmation_parser.form_action
                    or confirmation_parser.form_method != "post"
                    or not confirmation_parser.has_yes_button
                ):

                    raise RuntimeError(
                        "Kunne ikke finde den forventede "
                        "bekræftelsesformular i Acadre."
                    )

                # --------------------------------------------
                # Kontrollér bekræftelsens betydning.
                # --------------------------------------------

                confirmation_text = " ".join(
                    " ".join(
                        confirmation_parser.text_parts
                    ).split()
                ).casefold()

                expected_texts = (
                    "Disse dokumenter er ulåste "
                    "og/eller har ulåste bilag tilknyttet.",

                    "Hvis du fortsætter, "
                    "låses dokumenter og bilag.",

                    "Ønsker du stadig at afslutte sagen?",
                )

                if not all(
                    text.casefold() in confirmation_text
                    for text in expected_texts
                ):

                    raise RuntimeError(
                        "Acadre returnerede et ukendt "
                        "bekræftelsesspørgsmål. "
                        "Automatisk bekræftelse er afbrudt."
                    )

                # --------------------------------------------
                # Aflæs servergenererede formularfelter.
                # --------------------------------------------

                confirmation_fields = dict(
                    confirmation_parser.fields
                )

                required_fields = {
                    "CommitResultId",
                    "PostCommitActionId",
                    "UserAnswer",
                }

                if not required_fields.issubset(
                    confirmation_fields
                ):

                    raise RuntimeError(
                        "Bekræftelsesformularen mangler "
                        "nødvendige felter."
                    )

                field_names = [
                    name
                    for name, value
                    in confirmation_parser.fields
                ]

                if any(
                    field_names.count(name) != 1
                    for name in required_fields
                ):

                    raise RuntimeError(
                        "Bekræftelsesformularen indeholder "
                        "dublerede obligatoriske felter."
                    )

                commit_result_id = confirmation_fields[
                    "CommitResultId"
                ].strip()

                post_commit_action_id = confirmation_fields[
                    "PostCommitActionId"
                ].strip()

                if (
                    not commit_result_id
                    or not post_commit_action_id
                ):

                    raise RuntimeError(
                        "Bekræftelsesformularen mangler "
                        "servergenererede ID'er."
                    )

                if query.get("commitResultId") != [
                    commit_result_id
                ]:

                    raise RuntimeError(
                        "CommitResultId i formularen "
                        "matcher ikke det aktuelle redirect."
                    )

                # --------------------------------------------
                # Dan POST-payload.
                #
                # Bevar alle servergenererede hidden fields.
                # Overskriv udelukkende UserAnswer med Yes.
                # --------------------------------------------

                confirmation_payload = [
                    (
                        name,
                        "Yes"
                        if name == "UserAnswer"
                        else value,
                    )
                    for name, value
                    in confirmation_parser.fields
                ]

                confirmation_url = urljoin(
                    redirect_url,
                    confirmation_parser.form_action,
                )

                parsed_confirmation_url = urlparse(
                    confirmation_url
                )

                if (
                    parsed_confirmation_url.scheme
                    != urlparse(ACADRE_BASE_URL).scheme

                    or parsed_confirmation_url.netloc
                    != urlparse(ACADRE_BASE_URL).netloc

                    or parsed_confirmation_url.path
                    != "/Frontend/CM/Case/ExecutePostCommitAction"
                ):

                    raise RuntimeError(
                        "Bekræftelsesformularen peger "
                        "på et uventet endpoint."
                    )

                # --------------------------------------------
                # Bekræft låsning af dokumenter og bilag
                # samt afslutning af sagen via API.
                # --------------------------------------------

                logger.info(
                    "Bekræfter låsning af dokumenter "
                    "og bilag ved afslutning af sagen."
                )

                confirmation_response = (
                    await page.context.request.post(
                        confirmation_url,
                        data=urlencode(
                            confirmation_payload
                        ),
                        headers={
                            "Content-Type": (
                                "application/x-www-form-urlencoded"
                            ),
                            "Origin": ACADRE_BASE_URL,
                            "Referer": redirect_url,
                        },
                        max_redirects=0,
                        timeout=timeout_ms,
                    )
                )

                confirmation_sent = True

                try:

                    if confirmation_response.status not in {
                        301,
                        302,
                        303,
                    }:

                        raise RuntimeError(
                            "ExecutePostCommitAction "
                            "returnerede ikke det "
                            "forventede redirect. "
                            "HTTP-status: "
                            f"{confirmation_response.status}"
                        )

                    location = (
                        confirmation_response.headers.get(
                            "location"
                        )
                    )

                    if not location:

                        raise RuntimeError(
                            "ExecutePostCommitAction "
                            "returnerede ingen Location-header."
                        )

                    redirect_url = urljoin(
                        confirmation_url,
                        location,
                    )

                finally:

                    await confirmation_response.dispose()

                # Fortsæt det eksisterende redirect-forløb.
                continue

            # ------------------------------------------------
            # Ukendt side efter Gem.
            # ------------------------------------------------

            raise RuntimeError(
                "Acadre returnerede en uventet side "
                f"efter Gem. URL: {redirect_url}"
            )

        finally:

            await response.dispose()

    else:

        raise RuntimeError(
            "For mange redirects efter statusændring."
        )

    logger.info(
        "Acadre batchId: %s.",
        batch_id,
    )

    # ========================================================
    # SLUT: TRIN 6
    # ========================================================

    # ========================================================
    # TRIN 7: AFVENT BATCHOPERATION
    # ========================================================

    if batch_id:

        deadline = (
            time.monotonic()
            + timeout_ms / 1000
        )

        while time.monotonic() < deadline:

            remaining_ms = max(
                1,
                int(
                    (
                        deadline - time.monotonic()
                    ) * 1000
                ),
            )

            response = await page.context.request.post(
                status_api_url,
                headers={
                    "Accept": "application/json",
                    "Content-Type": "application/json",
                    "X-Requested-With": "XMLHttpRequest",
                    "Origin": ACADRE_BASE_URL,
                    "Referer": redirect_url,
                },
                data={
                    "batchId": batch_id,
                },
                timeout=remaining_ms,
            )

            try:

                if not response.ok:

                    raise RuntimeError(
                        "GetChangeCaseStatus fejlede. "
                        f"HTTP-status: {response.status}"
                    )

                result = await response.json()

            finally:

                await response.dispose()

            if result.get("Success") is not True:

                raise RuntimeError(
                    "Acadre returnerede fejl "
                    "ved statusændringen."
                )

            result_object = result.get(
                "ResultObject"
            )

            if not isinstance(result_object, dict):

                raise RuntimeError(
                    "Acadre returnerede intet ResultObject."
                )

            items = result_object.get(
                "Items"
            ) or []

            case_items = [
                item
                for item in items
                if (
                    str(item.get("Id"))
                    == normalized_case_id
                    and not item.get("IsChild")
                )
            ]

            for item in case_items:

                if (
                    item.get("IsFailed")
                    or item.get("IsCanceled")
                ):

                    raise RuntimeError(
                        "Acadre-statusændringen fejlede "
                        "eller blev annulleret."
                    )

            if result_object.get("IsCompleted") is True:

                if len(case_items) != 1:

                    raise RuntimeError(
                        "Kunne ikke identificere sagen "
                        "entydigt i batchresultatet."
                    )

                if (
                    case_items[0].get("IsSuccess")
                    is not True
                ):

                    raise RuntimeError(
                        "Batchoperationen blev afsluttet "
                        "uden bekræftet statusskift."
                    )

                logger.info(
                    "Acadres batchoperation er gennemført."
                )

                break

            logger.info(
                "Acadre arbejder fortsat på statusskiftet."
            )

            await asyncio.sleep(1)

        else:

            raise TimeoutError(
                "Acadre-statusændringen blev ikke "
                "færdig inden timeout. "
                f"BatchId: {batch_id}"
            )

    # ========================================================
    # TRIN 8: VERIFICÉR SAGEN VIA REDIGERINGSFORMULAREN
    # ========================================================

    logger.info(
        "Verificerer sagens faktiske status."
    )

    actual_status = None

    response = await page.context.request.get(
        edit_url,
        timeout=timeout_ms,
    )

    try:

        if response.ok:

            verification_html = await response.text()

            verification_parser = AcadreEditFormParser()

            verification_parser.feed(
                verification_html
            )

            verification_parser.close()

            verification_data = dict(
                verification_parser.fields
            )

            verification_profile_id = (
                verification_data.get(
                    "entityProfileInstanceId",
                    "",
                )
            )

            verification_status_field = (
                f"profile_{verification_profile_id}_"
                "field_1de21e9e9a06480f845d3aaed2dfa078"
            )

            actual_status = verification_data.get(
                verification_status_field
            )

            logger.info(
                "Sagsstatus fra redigeringsformular: %r.",
                actual_status,
            )

    finally:

        await response.dispose()

    # ========================================================
    # TRIN 9: NY FALLBACK VIA SAGENS DETALJESIDE
    # ========================================================

    if actual_status != normalized_status:

        logger.info(
            "Status kunne ikke verificeres via "
            "redigeringsformularen. "
            "Kontrollerer sagens detaljeside."
        )

        details_status = await get_case_details_status()

        if details_status is not None:

            actual_status = details_status

    # ========================================================
    # TRIN 10: ENDELIG VERIFICERING
    # ========================================================

    if actual_status != normalized_status:

        raise RuntimeError(
            "Sagens status kunne ikke verificeres. "
            f"Forventet: {normalized_status}. "
            f"Modtaget: {actual_status}."
        )

    logger.info(
        "Sagsstatus ændret og verificeret. "
        "caseId=%s, status=%s.",
        normalized_case_id,
        normalized_status,
    )

    return {
        "case_id": normalized_case_id,
        "old_status": old_status,
        "status": normalized_status,
        "status_display_name": status_values[
            normalized_status
        ],
        "case_url": case_url,
        "batch_id": batch_id,
        "success": True,
        "already_correct": False,
    }


# ============================================================
# SLUT: change_case_status
# ============================================================

# ============================================================
# START: get_contact_by_cpr
# ============================================================

async def get_contact_by_cpr(
    page: Page,
    cpr: str,
    timeout_ms: int = 120_000,
) -> dict[str, Any]:
    """
    Finder en borger i Acadres eksterne kontaktregister.

    Funktionen opretter eller ændrer ingen sager.

    Output:
        found
        cpr
        name
        contact_type_id
    """

    import re
    import logging

    logger = logging.getLogger(__name__)

    if not isinstance(cpr, str):
        raise TypeError("CPR skal være tekst.")

    normalized_cpr = re.sub(r"[-\s]", "", cpr)

    if not re.fullmatch(r"[0-9]{10}", normalized_cpr):
        raise ValueError("CPR skal indeholde præcis 10 cifre.")

    if page.is_closed():
        raise RuntimeError("Acadre-siden er lukket.")

    url = (
        f"{ACADRE_BASE_URL}"
        "/Frontend/CM/Contact/GetGridContextData"
    )

    payload = {
        "Identifier": "LookupExternalContactPersonWithRole",
        "PageSize": 10,
        "PageIndex": 0,
        "SortingColumns": [
            {
                "ColumnKey": "contact-name",
                "Direction": "asc",
            }
        ],
        "UserAddressProvider": "3,2",
        "input-external-search-criteria-type": "1",
        "CriteriaId": normalized_cpr,
        "EsrText": "",
        "MunicipalityDropDown": "",
        "CriteriaText": "",
        "CriteriaTextBbr": "",
        "UserName": "",
        "Password": "",
        "PasswordUnsafe": "false",
        "CriteriaType": "1",
        "CriteriaValue": normalized_cpr,
        "Municipality": "",
        "FetchRelations": "false",
    }

    logger.info("Søger efter borger i Acadre.")

    response = await page.context.request.post(
        url,
        data=payload,
        headers={
            "Accept": "application/json",
            "Content-Type": "application/json",
            "X-Requested-With": "XMLHttpRequest",
            "Origin": ACADRE_BASE_URL,
        },
        timeout=timeout_ms,
    )

    try:

        if not response.ok:
            raise RuntimeError(
                "CPR-opslag i Acadre fejlede. "
                f"HTTP-status: {response.status}"
            )

        result = await response.json()

        items = result.get("Items")

        if not isinstance(items, list):
            raise RuntimeError(
                "Acadre returnerede ikke en gyldig kontaktliste."
            )

        if result.get("FoundItemsMoreThanLimit") is True:
            raise RuntimeError(
                "Acadre returnerede et begrænset søgeresultat."
            )

        matches = [
            item
            for item in items
            if str(item.get("Id")) == normalized_cpr
            and item.get("Type") == "ContactPerson"
        ]

        if not matches:
            logger.info("Borgeren blev ikke fundet i Acadre.")

            return {
                "found": False,
                "cpr": normalized_cpr,
                "name": None,
                "contact_type_id": None,
            }

        if len(matches) != 1:
            raise RuntimeError(
                "CPR-opslaget gav ikke et entydigt resultat."
            )

        contact = matches[0]

        values = {
            value["Key"]: value.get("Value")
            for value in contact.get("Values", [])
        }

        contact_name = str(
            values.get("contact-name-text") or ""
        ).strip()

        if not contact_name:
            raise RuntimeError(
                "Acadre returnerede ikke borgerens navn."
            )

        logger.info("Borgeren blev fundet entydigt i Acadre.")

        return {
            "found": True,
            "cpr": normalized_cpr,
            "name": contact_name,
            "contact_type_id": "3",
        }

    finally:
        await response.dispose()


# ============================================================
# SLUT: get_contact_by_cpr
# ============================================================


# ============================================================
# START: create_citizen_case_via_api
# ============================================================

async def create_citizen_case_via_api(
    page: Page,
    cpr: str,
    case_content: str,
    case_date: str | None,
    subject_code: str,
    facet_code: str,
    responsible_employee_id: str | int,
    responsible_unit_id: str | int,
    *,
    public_access_value: str,
    retention_code: str,
    access_code: str = "BS",
    case_status: str = "B",
    subject_display_text: str = "",
    facet_display_text: str = "",
    responsible_employee_text: str = "",
    responsible_unit_text: str = "",
    timeout_ms: int = 120_000,
    dry_run: bool = True,
) -> dict[str, Any]:
    """
    Opretter en CPR-tilknyttet borgersag i Acadre via API.

    Formularen opdateres individuelt efter ændringer
    i felter med data-refresh-on-change.

    Acadres egne profil-ID'er og updateCount genbruges.

    Sagstitel, automatisk slettekode og standarddato
    overskrives ikke.

    Ved dry_run=True sendes Gem-requestet ikke.
    """

    import asyncio
    import json
    import logging
    import re
    import time

    from collections import Counter
    from html import unescape
    from html.parser import HTMLParser
    from urllib.parse import (
        parse_qs,
        urljoin,
        urlparse,
        urlencode,
    )

    logger = logging.getLogger(__name__)

    # ========================================================
    # ACADRE-FELT-ID'ER
    # ========================================================

    FIELD_STATUS = "1de21e9e9a06480f845d3aaed2dfa078"
    FIELD_CASE_TYPE = "821439535b1c400a9ea2d572363257ab"

    FIELD_CONTACT = "3a9573ec37d84076a4524363c8cac940"
    FIELD_SELECTED_CONTACT = "75af6f6aad204043b653f22cb9d9671d"
    FIELD_CONTACT_CHANGED = "fcfc8802a31d41f3a4d322a0a8333120"

    FIELD_CONTENT = "ee1cc61d0bdb48459ecb9b371614c256"
    FIELD_SUBJECT = "8f82f00aa13d4dedba31fcae4d6ced67"
    FIELD_FACET = "eecf954b9e654d5395c9c5e0c82e3945"
    FIELD_PUBLIC_ACCESS = "f6832745b50f4a82bb1bbfd7be0feab0"

    FIELD_RETENTION = "00217b9c8bd347c8b76299d453796b9c"
    FIELD_DELETION = "3e4da631f8f74b709b39933b170f859f"

    FIELD_ACCESS_CODE = "ce09576ed8014c5384dc06cd1b9a04b4"

    FIELD_EMPLOYEE = "2441e634a72144b081e5fc3af2342a7f"
    FIELD_UNIT = "0eee4063baf3412cb7a10a3890c58bb8"
    FIELD_DATE = "1e9dce31c21c4d4bb85a627520075fa9"

    CONTROL_TITLE = "099ff008224a4eb8bf1b6506c406ceb7"

    create_url = (
        f"{ACADRE_BASE_URL}"
        "/Frontend/CM/Case/Create"
    )

    categories_url = (
        f"{ACADRE_BASE_URL}"
        "/Frontend/CM/Classification/GetAllCategories"
    )

    default_profile_url = (
        f"{ACADRE_BASE_URL}"
        "/Frontend/UserProfile/GetDefault"
    )

    normalized_cpr = ""
    contact_name = ""

    if page.is_closed():
        raise RuntimeError("Acadre-siden er lukket.")

    if type(dry_run) is not bool:
        raise TypeError("dry_run skal være True eller False.")

    if public_access_value not in {"1", "2", "3"}:
        raise ValueError("Ugyldig aktindsigtsværdi.")

    if retention_code not in {"B", "K", "K5", "K10"}:
        raise ValueError("Ugyldig kassationskode.")

    # ========================================================
    # ANONYMISERING AF LOGGING
    # ========================================================

    def anonymize(value):

        text = str(value)

        if normalized_cpr:
            text = text.replace(
                normalized_cpr,
                "<CPR>",
            )

        if contact_name:
            text = text.replace(
                contact_name,
                "<BORGERNAVN>",
            )

        return text

    # ========================================================
    # HTML-PARSER
    # ========================================================

    class AcadreCitizenFormParser(HTMLParser):

        def __init__(self):

            super().__init__(
                convert_charrefs=True,
            )

            self.in_form = False
            self.form_action = ""
            self.fields = []

            self.select_name = None
            self.select_options = []
            self.select_multiple = False

            self.textarea_name = None
            self.textarea_parts = []

            self.html = ""

        def handle_starttag(self, tag, attrs):

            attributes = dict(attrs)

            if tag == "form":

                action = str(
                    attributes.get("action") or ""
                )

                if "/Frontend/CM/Case/Create" in action:

                    self.in_form = True
                    self.form_action = action

                return

            if not self.in_form:
                return

            if "disabled" in attributes:
                return

            name = attributes.get("name")

            if tag == "input":

                if not name:
                    return

                field_type = str(
                    attributes.get("type") or "text"
                ).lower()

                if field_type in {
                    "button",
                    "submit",
                    "reset",
                    "file",
                    "image",
                }:
                    return

                if (
                    field_type in {"checkbox", "radio"}
                    and "checked" not in attributes
                ):
                    return

                default = (
                    "on"
                    if field_type in {"checkbox", "radio"}
                    else ""
                )

                self.fields.append(
                    (
                        name,
                        attributes.get("value", default) or "",
                    )
                )

            elif tag == "select":

                self.select_name = name
                self.select_options = []

                self.select_multiple = (
                    "multiple" in attributes
                )

            elif tag == "option" and self.select_name:

                self.select_options.append(
                    (
                        attributes.get("value", ""),
                        "selected" in attributes,
                    )
                )

            elif tag == "textarea" and name:

                self.textarea_name = name
                self.textarea_parts = []

        def handle_data(self, data):

            if self.textarea_name:
                self.textarea_parts.append(data)

        def handle_endtag(self, tag):

            if tag == "select":

                if self.select_name:

                    selected = [
                        value
                        for value, is_selected
                        in self.select_options
                        if is_selected
                    ]

                    if (
                        not selected
                        and self.select_options
                        and not self.select_multiple
                    ):

                        selected = [
                            self.select_options[0][0]
                        ]

                    for value in selected:

                        self.fields.append(
                            (
                                self.select_name,
                                value,
                            )
                        )

                self.select_name = None
                self.select_options = []
                self.select_multiple = False

            elif tag == "textarea":

                if self.textarea_name:

                    self.fields.append(
                        (
                            self.textarea_name,
                            "".join(self.textarea_parts),
                        )
                    )

                self.textarea_name = None
                self.textarea_parts = []

            elif tag == "form":

                self.in_form = False

    # ========================================================
    # INTERNE HJÆLPEFUNKTIONER
    # ========================================================

    def parse_form(html):

        parser = AcadreCitizenFormParser()
        parser.html = html

        parser.feed(html)
        parser.close()

        fields = dict(parser.fields)

        profile_id = fields.get(
            "entityProfileInstanceId"
        )

        positioning_profile_id = fields.get(
            "positioningEntityProfileInstanceId"
        )

        update_count = fields.get("updateCount")

        if not profile_id:
            raise RuntimeError(
                "Acadres entityProfileInstanceId mangler."
            )

        if not positioning_profile_id:
            raise RuntimeError(
                "Acadres positioningEntityProfileInstanceId mangler."
            )

        if not parser.form_action:
            raise RuntimeError(
                "Acadres Create-formular blev ikke fundet."
            )

        if not str(update_count or "").isdigit():
            raise RuntimeError(
                "Acadres updateCount mangler eller er ugyldig."
            )

        logger.info(
            "Formularens entityProfileInstanceId: %s",
            profile_id,
        )

        logger.info(
            "Formularens positioningEntityProfileInstanceId: %s",
            positioning_profile_id,
        )

        logger.info(
            "Formularens updateCount: %r",
            update_count,
        )

        return parser, fields, profile_id

    def field(profile_id, field_id):

        return f"profile_{profile_id}_field_{field_id}"

    def set_field(
        fields,
        profile_id,
        field_id,
        value,
    ):

        name = field(profile_id, field_id)

        if name not in fields:

            raise RuntimeError(
                f"Acadre-feltet {field_id} mangler."
            )

        fields[name] = str(value)

    def set_text_field(
        fields,
        profile_id,
        field_id,
        value,
    ):

        prefix = (
            f"{field(profile_id, field_id)}-text-"
        )

        matches = [
            name
            for name in fields
            if name.startswith(prefix)
        ]

        if len(matches) != 1:

            raise RuntimeError(
                "Kunne ikke identificere tekstfeltet "
                f"for {field_id}."
            )

        fields[matches[0]] = str(value)

    def get_field(
        fields,
        profile_id,
        field_id,
    ):

        return fields.get(
            field(profile_id, field_id),
            "",
        )

    # ========================================================
    # START: build_payload
    # ========================================================

    def build_payload(parser, fields):

        original = dict(parser.fields)

        payload = []

        # Hent cancelUrl fra Acadres formular-action.
        # Browseren sender den både i URL og POST-body.

        post_url = get_post_url(parser)

        query_params = parse_qs(
            urlparse(post_url).query
        )

        cancel_url = query_params.get(
            "cancelUrl",
            [""],
        )[0]

        if cancel_url and "cancelUrl" not in fields:

            payload.append(
                ("cancelUrl", cancel_url)
            )

        # Genbrug formularens originale felter og rækkefølge.

        for name, value in parser.fields:

            changed = (
                fields.get(name)
                != original.get(name)
            )

            field_value = (
                fields[name]
                if changed
                else value
            )

            # Efterlign browserens normalisering af tekstfelter.
            # JSON-felter og textarea ændres ikke.

            if "-text-" in name:

                field_value = (
                    field_value
                    .replace("\r", "")
                    .replace("\n", "")
                )

            payload.append(
                (
                    name,
                    field_value,
                )
            )

        # Tilføj eventuelle nye formularfelter.

        for name, value in fields.items():

            if name not in original:

                if "-text-" in name:

                    value = (
                        value
                        .replace("\r", "")
                        .replace("\n", "")
                    )

                payload.append(
                    (
                        name,
                        value,
                    )
                )

        logger.info(
            "Payload cancelUrl: %r",
            dict(payload).get("cancelUrl"),
        )

        logger.info(
            "Antal formularfelter i payload: %s",
            len(payload),
        )

        return payload

    # ========================================================
    # SLUT: build_payload
    # ========================================================
    
    def get_post_url(parser):

        post_url = urljoin(
            create_url,
            parser.form_action,
        )

        parsed = urlparse(post_url)
        expected = urlparse(ACADRE_BASE_URL)

        if (
            parsed.scheme != expected.scheme
            or parsed.netloc != expected.netloc
            or parsed.path != "/Frontend/CM/Case/Create"
        ):

            raise RuntimeError(
                "Create-formularens action er uventet."
            )

        return post_url

    # ========================================================
    # LOG ACADRES VALIDERINGSFEJL
    # ========================================================

    def log_validation_errors(html):

        matches = re.findall(
            r'<div\b[^>]*class="[^"]*strip__content[^"]*"[^>]*>'
            r'(.*?)</div>',
            html,
            flags=re.IGNORECASE | re.DOTALL,
        )

        messages = []

        for match in matches:

            text = re.sub(
                r"<br\s*/?>",
                "\n",
                match,
                flags=re.IGNORECASE,
            )

            text = re.sub(
                r"<[^>]+>",
                "",
                text,
            )

            text = unescape(text).strip()

            if text:

                messages.append(text)

        if messages:

            for message in messages:

                logger.info(
                    "Acadre validering: %s",
                    anonymize(message),
                )

        else:

            logger.info(
                "Ingen valideringsbeskeder fundet."
            )

        return messages

    # ========================================================
    # LÆS AUTOMATISK SAGSTITEL
    # ========================================================

    class TitleParser(HTMLParser):

        def __init__(self):

            super().__init__(
                convert_charrefs=True,
            )

            self.in_title_control = False
            self.control_depth = 0
            self.capture_value = False
            self.parts = []

        def handle_starttag(self, tag, attrs):

            attributes = dict(attrs)

            classes = set(
                str(
                    attributes.get("class") or ""
                ).split()
            )

            element_id = str(
                attributes.get("id") or ""
            )

            if (
                tag == "div"
                and element_id.endswith(
                    f"_control_{CONTROL_TITLE}"
                )
            ):

                self.in_title_control = True
                self.control_depth = 1

                return

            if not self.in_title_control:
                return

            if tag == "div":

                self.control_depth += 1

                if (
                    "control-label" in classes
                    and "view-label-container" not in classes
                ):

                    self.capture_value = True

        def handle_data(self, data):

            if (
                self.in_title_control
                and self.capture_value
            ):

                self.parts.append(data)

        def handle_endtag(self, tag):

            if (
                tag == "div"
                and self.in_title_control
            ):

                self.control_depth -= 1

                if self.control_depth <= 0:

                    self.in_title_control = False
                    self.capture_value = False

    def get_generated_title(html):

        title_parser = TitleParser()

        title_parser.feed(html)
        title_parser.close()

        return " ".join(
            "".join(title_parser.parts).split()
        ).strip()

    def log_generated_title(parser):

        title = get_generated_title(parser.html)

        logger.info(
            "Automatisk sagstitel genereret: %s",
            bool(title),
        )

        return title

    # ========================================================
    # HEADERS
    # ========================================================

    def get_form_headers(post_url):

        return {
            "Accept": (
                "text/html,application/xhtml+xml,"
                "application/xml;q=0.9,*/*;q=0.8"
            ),
            "Accept-Language": "da,en;q=0.9",
            "Cache-Control": "max-age=0",
            "Content-Type": (
                "application/x-www-form-urlencoded"
            ),
            "Origin": ACADRE_BASE_URL,
            "Referer": post_url,
        }

    # ========================================================
    # GET DEFAULT
    # ========================================================

    async def fetch_default_profile(post_url):

        response = await page.context.request.get(
            default_profile_url,
            params={
                "_": str(int(time.time() * 1000)),
            },
            headers={
                "Accept": (
                    "application/json, text/javascript,"
                    " */*; q=0.01"
                ),
                "Accept-Language": "da,en;q=0.9",
                "X-Requested-With": "XMLHttpRequest",
                "Referer": post_url,
            },
            max_redirects=0,
            timeout=timeout_ms,
        )

        try:

            logger.info(
                "GetDefault HTTP-status: %s",
                response.status,
            )

            if not response.ok:

                raise RuntimeError(
                    "Acadre GetDefault fejlede."
                )

        finally:

            await response.dispose()

    # ========================================================
    # GET ALL CATEGORIES
    # ========================================================

    async def fetch_all_categories(
        post_url,
        principle="KL Koder",
    ):

        category_payload = [
            ("Principles[]", principle),
            ("NeedToShowClassificationSet", "true"),
            ("AutoCheckChildNodes", "false"),
            ("IsMultiselectSupported", "false"),
            ("AllowToSelectAnyCategory", "false"),
            ("ShowExpiredCategoriesCheckBox", "false"),
            ("IncludeDisabledCategories", "false"),
            ("AdminUnitId", str(responsible_unit_id)),
            ("AccessCodeLiteral", access_code),
            ("SupportedEntityTypes[]", "3"),
            ("SupportedEntityTypes[]", "4"),
        ]

        response = await page.context.request.post(
            categories_url,
            data=urlencode(category_payload),
            headers={
                "Accept": (
                    "application/json, text/javascript,"
                    " */*; q=0.01"
                ),
                "Content-Type": (
                    "application/x-www-form-urlencoded"
                ),
                "Accept-Language": "da,en;q=0.9",
                "X-Requested-With": "XMLHttpRequest",
                "Origin": ACADRE_BASE_URL,
                "Referer": post_url,
            },
            max_redirects=0,
            timeout=timeout_ms,
        )

        try:

            logger.info(
                "GetAllCategories (%s) HTTP-status: %s",
                principle,
                response.status,
            )

            if not response.ok:

                raise RuntimeError(
                    "Acadre GetAllCategories fejlede."
                )

        finally:

            await response.dispose()

    # ========================================================
    # REFRESH FORMULAR
    # ========================================================

    async def refresh_form(
        parser,
        fields,
        operation,
    ):

        fields["refresh"] = "true"

        old_update_count = fields.get(
            "updateCount"
        )

        post_url = get_post_url(parser)

        logger.info(
            "========== REFRESH: %s ==========",
            operation,
        )

        logger.info(
            "updateCount før POST: %s",
            old_update_count,
        )

        await fetch_default_profile(post_url)

        payload = build_payload(
            parser,
            fields,
        )

        response = await page.context.request.post(
            post_url,
            data=urlencode(payload),
            headers=get_form_headers(post_url),
            max_redirects=0,
            timeout=timeout_ms,
        )

        try:

            logger.info(
                "Refresh HTTP-status: %s",
                response.status,
            )

            if response.status != 200:

                raise RuntimeError(
                    f"Refresh efter {operation} fejlede. "
                    f"HTTP-status: {response.status}"
                )

            html = await response.text()

            new_parser, new_fields, new_profile_id = (
                parse_form(html)
            )

            logger.info(
                "updateCount efter POST: %s",
                new_fields.get("updateCount"),
            )

            log_validation_errors(html)

            log_generated_title(new_parser)

            logger.info(
                "Kontaktvalgsflag: %r",
                get_field(
                    new_fields,
                    new_profile_id,
                    FIELD_CONTACT_CHANGED,
                ),
            )

            logger.info(
                "========== SLUT REFRESH =========="
            )

            return (
                new_parser,
                new_fields,
                new_profile_id,
            )

        finally:

            await response.dispose()

    # ========================================================
    # TRIN 1: HENT OPRETTELSESFORMULAR
    # ========================================================

    logger.info(
        "TRIN 1: Henter Acadre Create-formular."
    )

    response = await page.context.request.get(
        create_url,
        timeout=timeout_ms,
    )

    try:

        if not response.ok:

            raise RuntimeError(
                "Create-formularen kunne ikke hentes."
            )

        parser, fields, profile_id = parse_form(
            await response.text()
        )

    finally:

        await response.dispose()

    # ========================================================
    # TRIN 2: VÆLG BGSAG
    # ========================================================

    logger.info(
        "TRIN 2: Vælger BGSAG."
    )

    set_field(
        fields,
        profile_id,
        FIELD_CASE_TYPE,
        "BGSAG",
    )

    parser, fields, profile_id = await refresh_form(
        parser,
        fields,
        "Valg af BGSAG",
    )

    # ========================================================
    # TRIN 3: FIND BORGER
    # ========================================================

    logger.info(
        "TRIN 3: Finder borger i Acadre."
    )

    contact = await get_contact_by_cpr(
        page=page,
        cpr=cpr,
        timeout_ms=timeout_ms,
    )

    if not contact["found"]:

        return {
            "success": False,
            "created": False,
            "dry_run": dry_run,
            "cpr_valid": False,
            "case_id": None,
            "case_url": None,
        }

    normalized_cpr = contact["cpr"]
    contact_name = contact["name"]

    # ========================================================
    # TRIN 4: TILKNYT SAGSPART
    # ========================================================

    logger.info(
        "TRIN 4: Tilknytter borger som sagspart."
    )

    external_contact_id = json.dumps(
        {
            "externalId": normalized_cpr,
            "contactTypeId": "3",
            "username": "",
            "password": "",
            "passwordUnsafe": "false",
        },
        ensure_ascii=False,
        separators=(",", ":"),
    )

    selected_party_id = json.dumps(
        {
            "externalId": normalized_cpr,
            "contactTypeId": "3",
        },
        ensure_ascii=False,
        separators=(",", ":"),
    )

    contact_payload = json.dumps(
        {
            "id": external_contact_id,
            "selectedPartyInfos": [
                {
                    "id": selected_party_id,
                    "name": contact_name,
                }
            ],
            "contactName": contact_name,
            "contactIdentity": normalized_cpr,
        },
        ensure_ascii=False,
        separators=(",", ":"),
    )

    set_field(
        fields,
        profile_id,
        FIELD_CONTACT,
        contact_payload,
    )

    set_text_field(
        fields,
        profile_id,
        FIELD_CONTACT,
        normalized_cpr,
    )

    set_field(
        fields,
        profile_id,
        FIELD_CONTACT_CHANGED,
        "True",
    )

    parser, fields, profile_id = await refresh_form(
        parser,
        fields,
        "Tilknytning af sagspart",
    )

    # ========================================================
    # KONTROLLÉR SAGSPART
    # ========================================================

    def verify_party(
        current_fields,
        current_profile_id,
    ):

        party_value = get_field(
            current_fields,
            current_profile_id,
            FIELD_SELECTED_CONTACT,
        )

        if not party_value:

            raise RuntimeError(
                "Acadre har ikke bekræftet sagsparten."
            )

        party = json.loads(party_value)

        identity = json.loads(
            party["id"]
        )

        if (
            identity.get("externalId") != normalized_cpr
            or identity.get("contactTypeId") != "3"
        ):

            raise RuntimeError(
                "Acadres valgte sagspart matcher ikke CPR."
            )

        logger.info(
            "Primær sagspart matcher: True"
        )

        logger.info(
            "Valgt sagspart JSON: %s",
            anonymize(party_value),
        )

        logger.info(
            "Kontaktopslag JSON: %s",
            anonymize(
                get_field(
                    current_fields,
                    current_profile_id,
                    FIELD_CONTACT,
                )
            ),
        )

        logger.info(
            "Kontaktvalgsflag: %r",
            get_field(
                current_fields,
                current_profile_id,
                FIELD_CONTACT_CHANGED,
            ),
        )

    verify_party(
        fields,
        profile_id,
    )

    # ========================================================
    # TRIN 5: SAGSANSVARLIG
    # ========================================================

    logger.info(
        "TRIN 5: Vælger sagsansvarlig."
    )

    set_field(
        fields,
        profile_id,
        FIELD_EMPLOYEE,
        responsible_employee_id,
    )

    set_text_field(
        fields,
        profile_id,
        FIELD_EMPLOYEE,
        responsible_employee_text,
    )

    parser, fields, profile_id = await refresh_form(
        parser,
        fields,
        "Sagsansvarlig",
    )

    verify_party(fields, profile_id)

    # ========================================================
    # TRIN 6: SAGSANSVARLIG ENHED
    # ========================================================

    logger.info(
        "TRIN 6: Vælger sagsansvarlig enhed."
    )

    set_field(
        fields,
        profile_id,
        FIELD_UNIT,
        responsible_unit_id,
    )

    set_text_field(
        fields,
        profile_id,
        FIELD_UNIT,
        responsible_unit_text,
    )

    parser, fields, profile_id = await refresh_form(
        parser,
        fields,
        "Sagsansvarlig enhed",
    )

    verify_party(fields, profile_id)

    # ========================================================
    # TRIN 7: ADGANGSKODE
    # ========================================================

    logger.info(
        "TRIN 7: Kontrollerer adgangskode."
    )

    current_access_code = get_field(
        fields,
        profile_id,
        FIELD_ACCESS_CODE,
    )

    if current_access_code != access_code:

        set_field(
            fields,
            profile_id,
            FIELD_ACCESS_CODE,
            access_code,
        )

        parser, fields, profile_id = await refresh_form(
            parser,
            fields,
            "Adgangskode",
        )

    else:

        logger.info(
            "Adgangskoden er allerede korrekt: %s",
            access_code,
        )

    verify_party(fields, profile_id)

    # ========================================================
    # TRIN 8: EMNE
    # ========================================================

    logger.info(
        "TRIN 8: Vælger emne."
    )

    await fetch_all_categories(
        get_post_url(parser),
        "KL Koder",
    )

    set_field(
        fields,
        profile_id,
        FIELD_SUBJECT,
        json.dumps(
            [
                {
                    "principleId": "KL Koder",
                    "categoryId": subject_code,
                }
            ],
            separators=(",", ":"),
        ),
    )

    set_text_field(
        fields,
        profile_id,
        FIELD_SUBJECT,
        subject_display_text or subject_code,
    )

    parser, fields, profile_id = await refresh_form(
        parser,
        fields,
        "Emne",
    )

    verify_party(fields, profile_id)

    # ========================================================
    # TRIN 9: FACET
    # ========================================================

    logger.info(
        "TRIN 9: Vælger facet."
    )

    await fetch_all_categories(
        get_post_url(parser),
        "Facetter",
    )

    set_field(
        fields,
        profile_id,
        FIELD_FACET,
        json.dumps(
            [
                {
                    "principleId": "Facetter",
                    "categoryId": facet_code,
                }
            ],
            separators=(",", ":"),
        ),
    )

    set_text_field(
        fields,
        profile_id,
        FIELD_FACET,
        facet_display_text or facet_code,
    )

    parser, fields, profile_id = await refresh_form(
        parser,
        fields,
        "Facet",
    )

    verify_party(fields, profile_id)

    # ========================================================
    # TRIN 10: ØVRIGE SAGSOPLYSNINGER
    # ========================================================

    logger.info(
        "TRIN 10: Udfylder øvrige sagsoplysninger."
    )

    requested_fields = {
        FIELD_STATUS: case_status,
        FIELD_CASE_TYPE: "BGSAG",
        FIELD_CONTENT: case_content,
        FIELD_PUBLIC_ACCESS: public_access_value,
    }

    if case_date is not None:

        requested_fields[FIELD_DATE] = case_date

    for field_id, value in requested_fields.items():

        set_field(
            fields,
            profile_id,
            field_id,
            value,
        )

    # ========================================================
    # TRIN 11: SIDSTE REFRESH
    # ========================================================

    parser, fields, profile_id = await refresh_form(
        parser,
        fields,
        "Øvrige sagsoplysninger",
    )

    verify_party(fields, profile_id)

    # ========================================================
    # TRIN 12: KONTROLLÉR FORMULAR
    # ========================================================

    expected_fields = {
        **requested_fields,
        FIELD_ACCESS_CODE: access_code,
        FIELD_EMPLOYEE: responsible_employee_id,
        FIELD_UNIT: responsible_unit_id,
    }

    mismatches = []

    for field_id, expected_value in expected_fields.items():

        actual_value = get_field(
            fields,
            profile_id,
            field_id,
        )

        matches = (
            str(actual_value).lstrip("\r\n")
            == str(expected_value).lstrip("\r\n")
        )

        logger.info(
            "Felt %s matcher: %s",
            field_id,
            matches,
        )

        if not matches:

            mismatches.append(field_id)

    expected_classifications = {
        FIELD_SUBJECT: [
            {
                "principleId": "KL Koder",
                "categoryId": subject_code,
            }
        ],
        FIELD_FACET: [
            {
                "principleId": "Facetter",
                "categoryId": facet_code,
            }
        ],
    }

    for field_id, expected in expected_classifications.items():

        actual = json.loads(
            get_field(
                fields,
                profile_id,
                field_id,
            ) or "[]"
        )

        logger.info(
            "Klassifikation %s: forventet=%r modtaget=%r",
            field_id,
            expected,
            actual,
        )

        if actual != expected:

            mismatches.append(field_id)

    if mismatches:

        raise RuntimeError(
            "Acadre bevarede ikke alle sagsoplysninger: "
            + ", ".join(mismatches)
        )

    generated_title = log_generated_title(parser)

    if not generated_title:

        logger.warning(
            "Acadres automatiske sagstitel "
            "kunne ikke aflæses."
        )

    # ========================================================
    # KASSATIONSKODE OG SLETTEKODE
    # ========================================================

    deletion_code = get_field(
        fields,
        profile_id,
        FIELD_DELETION,
    )

    logger.info(
        "Automatisk slettekode: %r",
        deletion_code,
    )

    logger.info(
        "Kassationskode før ændring: %r",
        get_field(
            fields,
            profile_id,
            FIELD_RETENTION,
        ),
    )

    set_field(
        fields,
        profile_id,
        FIELD_RETENTION,
        retention_code,
    )

    # ========================================================
    # TRIN 13: KLARGØR GEM-PAYLOAD
    # ========================================================

    fields["refresh"] = "false"

    post_url = get_post_url(parser)

    payload = build_payload(
        parser,
        fields,
    )

    encoded_payload = urlencode(payload)

    duplicates = {
        name: count
        for name, count in Counter(
            name for name, _ in payload
        ).items()
        if count > 1
    }

    logger.info(
        "========== GEM PAYLOAD =========="
    )

    logger.info(
        "Antal formularfelter: %s",
        len(payload),
    )

    logger.info(
        "Dublerede formularfelter: %s",
        duplicates,
    )

    logger.info(
        "Payload størrelse: %s bytes",
        len(encoded_payload.encode("utf-8")),
    )

    for name, value in payload:

        # Personoplysninger og sagsindhold
        # må ikke fremgå af loggen.

        if FIELD_CONTENT in name:

            safe_value = "<SAGSINDHOLD>"

        elif (
            FIELD_CONTACT in name
            or FIELD_SELECTED_CONTACT in name
        ):

            safe_value = anonymize(value)

        else:

            safe_value = anonymize(value)

        logger.info(
            "%s = %r",
            name,
            safe_value,
        )

    logger.info(
        "========== SLUT GEM PAYLOAD =========="
    )

    logger.info(
        "Endelig updateCount: %s",
        fields.get("updateCount"),
    )

    logger.info(
        "Endelig kontaktvalgsflag: %r",
        get_field(
            fields,
            profile_id,
            FIELD_CONTACT_CHANGED,
        ),
    )

    # ========================================================
    # TRIN 14: DRY RUN
    # ========================================================

    if dry_run:

        logger.info(
            "DRY RUN: Borgersagen gemmes ikke."
        )

        return {
            "success": True,
            "created": False,
            "dry_run": True,
            "cpr_valid": True,
            "case_id": None,
            "case_url": None,
            "case_type": "BGSAG",
            "subject_code": subject_code,
            "facet_code": facet_code,
            "access_code": access_code,
            "retention_code": retention_code,
            "deletion_code": deletion_code,
            "public_access_value": public_access_value,
        }

    # ========================================================
    # TRIN 15: GEM BORGERSAG
    # ========================================================

    logger.info(
        "TRIN 15: Gemmer borgersagen i Acadre."
    )

    await fetch_all_categories(post_url)
    await fetch_default_profile(post_url)

    response = await page.context.request.post(
        post_url,
        data=encoded_payload,
        headers=get_form_headers(post_url),
        max_redirects=0,
        timeout=timeout_ms,
    )

    try:

        logger.info(
            "Gem HTTP-status: %s",
            response.status,
        )

        location = response.headers.get(
            "location"
        )

        logger.info(
            "Gem Location-header: %r",
            location,
        )

        if response.status not in {301, 302, 303}:

            log_validation_errors(
                await response.text()
            )

            raise RuntimeError(
                "Acadre returnerede ikke et redirect "
                "efter Gem."
            )

        if not location:

            raise RuntimeError(
                "Gem-requestet returnerede ingen Location-header."
            )

        redirect_url = urljoin(
            response.url,
            location,
        )

    finally:

        await response.dispose()

    # ========================================================
    # TRIN 16: VENT EFTER GEM
    # ========================================================

    logger.info(
        "Venter 5 sekunder efter Gem."
    )

    await asyncio.sleep(5)

    # ========================================================
    # TRIN 17: FØLG REDIRECTS
    # ========================================================

    case_id = None
    case_url = None

    redirect_history = []

    for redirect_number in range(1, 11):

        parsed_url = urlparse(
            redirect_url
        )

        expected_url = urlparse(
            ACADRE_BASE_URL
        )

        if (
            parsed_url.netloc != expected_url.netloc
            or parsed_url.scheme != expected_url.scheme
        ):

            raise RuntimeError(
                "Acadre returnerede et uventet domæne."
            )

        logger.info(
            "Redirect %s: GET %s",
            redirect_number,
            redirect_url,
        )

        response = await page.context.request.get(
            redirect_url,
            headers={
                "Accept": (
                    "text/html,application/xhtml+xml,"
                    "application/xml;q=0.9,*/*;q=0.8"
                ),
                "Referer": post_url,
            },
            max_redirects=0,
            timeout=timeout_ms,
        )

        try:

            actual_url = response.url

            location = response.headers.get(
                "location"
            )

            redirect_history.append(
                {
                    "number": redirect_number,
                    "url": actual_url,
                    "status": response.status,
                    "location": location,
                }
            )

            logger.info(
                "Redirect %s HTTP-status: %s",
                redirect_number,
                response.status,
            )

            logger.info(
                "Redirect %s URL: %s",
                redirect_number,
                actual_url,
            )

            logger.info(
                "Redirect %s Location: %r",
                redirect_number,
                location,
            )

            if response.status in {301, 302, 303}:

                if not location:

                    raise RuntimeError(
                        "Redirect mangler Location-header."
                    )

                redirect_url = urljoin(
                    actual_url,
                    location,
                )

                await asyncio.sleep(2)

                continue

            actual_parsed_url = urlparse(
                actual_url
            )

            case_ids = parse_qs(
                actual_parsed_url.query
            ).get("caseId", [])

            if (
                response.ok
                and actual_parsed_url.path.endswith(
                    "/Case/Details"
                )
                and len(case_ids) == 1
                and case_ids[0].isdigit()
                and int(case_ids[0]) > 0
            ):

                case_id = case_ids[0]
                case_url = actual_url

                logger.info(
                    "Borgersagen er oprettet. Case ID: %s",
                    case_id,
                )

                break

            logger.error(
                "Endelig URL efter Gem: %s",
                actual_url,
            )

            log_validation_errors(
                await response.text()
            )

            break

        finally:

            await response.dispose()

    logger.info(
        "========== REDIRECT HISTORIK =========="
    )

    for entry in redirect_history:

        logger.info(
            "Redirect %s | Status=%s | URL=%s | Location=%r",
            entry["number"],
            entry["status"],
            entry["url"],
            entry["location"],
        )

    logger.info(
        "========== SLUT REDIRECT HISTORIK =========="
    )

    if not case_id:

        raise RuntimeError(
            "Acadre returnerede ikke en gyldig sagsdetaljeside "
            "efter Gem. Kontrollér Acadre inden genkørsel."
        )

    return {
        "success": True,
        "created": True,
        "dry_run": False,
        "cpr_valid": True,
        "case_id": case_id,
        "case_url": case_url,
        "case_type": "BGSAG",
        "retention_code": retention_code,
        "deletion_code": deletion_code,
    }

# ============================================================
# SLUT: create_citizen_case_via_api
# ============================================================