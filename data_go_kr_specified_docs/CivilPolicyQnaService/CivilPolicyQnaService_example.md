# 민원정책 질의응답조회서비스 Reqeust & Response example

## SERVICE NOTICE

1. 공공데이터포털 서비스 상세 페이지: `https://www.data.go.kr/data/15074671/openapi.do`
2. 현재 문서의 Request 파라미터는 가능한 전체 파라미터를 활용한 것이 아님. (API 전체 상세 스펙은 현재 폴더 안의 `CivilPolicyQnaService_full_document.md`)
3. `CivilPolicyQnaService_full_document.md` 파일에 기술된 내용에 추가로 공공데이터포털의 각 서비스 상세 페이지에서도 대략적인 내용을 제공하고 있음. (1번 항목)
4. `CivilPolicyQnaService/PolicyQnaList` API에서 `recordCountPerPage` 파라미터는 제한이 없는것으로 실측 확인함. `recordCountPerPage` 파라미터를 현재 응답 body에 있는 `15863`로 설정하고 요청해도 15863건이 모두 응답으로 옴. (에이전트가 스스로 실측이 필요하다고 판단될 경우, 50건 이내의 소규모 값으로 지정하는 것만을 허용한다. 해당 파라미터를 전체 건수로 지정하는 것을 금지한다(현재 상태에서 15863건))
5. `CivilPolicyQnaService/PolicyQnaList` 전체 응답(15863건)은 현재 디렉토리의 `CivilPolicyQnaList_full_response.json` 파일로 저장해 두었다. 해당 파일 전체를 읽는것은 금지한다. 해당 파일의 항목들을 추후 RDBMS에 저장할 계획은 있으나, 데이터 형태를 확인하기 위해서는 전체를 읽지 말고 파일 내용의 일부 Read만 허용한다. (ex. `head -n 100 CivilPolicyQnaList_full_response.json` / `tail -n 100 CivilPolicyQnaList_full_response.json` / ...)

## List API

### Request [GET] PolicyQnaList

baseURL: `https://apis.data.go.kr/1140100/CivilPolicyQnaService/PolicyQnaList`

parameter(query parameter):

```json
{
  "serviceKey":  "{SERVICE_KEY}",
  "firstIndex": 1,
  "recordCountPerPage": 15
}
```

### Response PolicyQnaList

```json
{
    "resultCode": "S00",
    "resultMessage": "15863(건) 조회되었습니다.",
    "resultCount": "15863",
    "resultList": [
        {
            "dutySctnNm": "tqapttn",
            "ancCode": "7150000",
            "ancName": "부산광역시교육청",
            "regDate": "20261204090205",
            "title": "자체 개발 업무 자동화 프로그램 (Content Binder)",
            "faqNo": "6917875"
        },
        {
            "dutySctnNm": "tqapttn",
            "ancCode": "3260000",
            "ancName": "부산광역시 서구",
            "regDate": "20261203175005",
            "title": "인감증명의 유효기간은 있습니까?",
            "faqNo": "6917871"
        },
        {
            "dutySctnNm": "tqapttn",
            "ancCode": "3260000",
            "ancName": "부산광역시 서구",
            "regDate": "20261203175005",
            "title": "배우자의 등초본 발급 방법",
            "faqNo": "6917870"
        },
        {
            "dutySctnNm": "tqapttn",
            "ancCode": "3260000",
            "ancName": "부산광역시 서구",
            "regDate": "20261203175004",
            "title": "대학교 졸업증명서를 받고 싶습니다. 구청에서도 발급 가능한가요?",
            "faqNo": "6917867"
        },
        {
            "dutySctnNm": "tqapttn",
            "ancCode": "3260000",
            "ancName": "부산광역시 서구",
            "regDate": "20261203175003",
            "title": "이혼신고를 하려면?",
            "faqNo": "6917866"
        },
        {
            "dutySctnNm": "tqapttn",
            "ancCode": "3260000",
            "ancName": "부산광역시 서구",
            "regDate": "20261203175001",
            "title": "법정대리인이 미성년자의 여권을 만들려고 하면",
            "faqNo": "6917860"
        },
        {
            "dutySctnNm": "tqapttn",
            "ancCode": "7140000",
            "ancName": "전남광주통합특별시교육청",
            "regDate": "20261203163319",
            "title": "신청기간이 지난 후에도 조기 입학 가능한가?",
            "faqNo": "6917855"
        },
        {
            "dutySctnNm": "tqapttn",
            "ancCode": "7140000",
            "ancName": "전남광주통합특별시교육청",
            "regDate": "20261203163303",
            "title": "학교 쪽문 개방으로 인한 불편함을 해소할 수 있는 방안 있나요?",
            "faqNo": "6917854"
        },
        {
            "dutySctnNm": "tqapttn",
            "ancCode": "3320000",
            "ancName": "부산광역시 북구",
            "regDate": "20261203154305",
            "title": "주민세(사업소분)은 개인사업자면 다 내야되는거 아닌가요?",
            "faqNo": "6917863"
        },
        {
            "dutySctnNm": "tqapttn",
            "ancCode": "3320000",
            "ancName": "부산광역시 북구",
            "regDate": "20261203154304",
            "title": "지방소득세 특별징수분 연말정산 환급 신청 방법",
            "faqNo": "6917864"
        },
        {
            "dutySctnNm": "tqapttn",
            "ancCode": "3320000",
            "ancName": "부산광역시 북구",
            "regDate": "20261203154303",
            "title": "종이 고지서 대신 휴대전화나 이메일로 지방세 고지서를 받아보려면 어떻게 신청하나요?",
            "faqNo": "6917858"
        },
        {
            "dutySctnNm": "tqapttn",
            "ancCode": "3320000",
            "ancName": "부산광역시 북구",
            "regDate": "20261203154301",
            "title": "대리인 제증명 서류발급 시 경우 필요서류",
            "faqNo": "6917851"
        },
        {
            "dutySctnNm": "tqapttn",
            "ancCode": "3260000",
            "ancName": "부산광역시 서구",
            "regDate": "20261203102555",
            "title": "개명신고를 하려면?",
            "faqNo": "6917856"
        },
        {
            "dutySctnNm": "tqapttn",
            "ancCode": "7150000",
            "ancName": "부산광역시교육청",
            "regDate": "20261202174734",
            "title": "본교 폐지 등에 따른 당해 학교의 학교  운영위원회 해산 여부",
            "faqNo": "6917849"
        },
        {
            "dutySctnNm": "tqapttn",
            "ancCode": "3320000",
            "ancName": "부산광역시 북구",
            "regDate": "20261201180200",
            "title": "중증장애인과 함께 살고 있는데요",
            "faqNo": "6917840"
        }
    ],
    "resultDebug": "2026-07-30 19:10:40, eapi12"
}
```

## Detail(Item) API

### Request [GET] PolicyQnaItem

baseURL: `https://apis.data.go.kr/1140100/CivilPolicyQnaService/PolicyQnaItem`

parameter(query parameter):

```json
{
  "serviceKey":  "{SERVICE_KEY}",
  "faqNo": 6917849,
  "dutySctnNm": "tqapttn"
}
```

### Response PolicyQnaItem

```json
{
    "resultCode": "S00",
    "resultMessage": "1(건) 조회되었습니다.",
    "resultData": {
        "faqNo": "6917849",
        "dutySctnNm": "tqapttn",
        "qnaTitl": "본교 폐지 등에 따른 당해 학교의 학교  운영위원회 해산 여부",
        "qstnCntnCl": "&apos;과소규모학교 통폐합 계획에 따라 본교 폐지 및 분교장으로 격하\n되는 당해 학교의 학교운영위원회는 어떻게 되나요?",
        "ansCntnCl": "｢부산광역시 공립 유치원 및 학교 운영위원회 설치운영에 관한 조례｣ 제2조제2항에 따라 분교는 본교의 학교운영&lt;br /&gt;\n위원회로 대체하도록 정하였으므로, 기존에 구성됐던 학교운영위원회는 당연 해산 사유에 해당 될 것입니다.",
        "ancName": "부산광역시교육청",
        "deptName": "부산광역시교육청 행정국 학생학부모지원과",
        "regDate": "20261202",
        "ancCode": "7150000",
        "deptCode": "7150682",
        "lawList": [
            {
                "fullName": "부산광역시 공립 유치원 및 학교 운영위원회 설치ㆍ운영에 관한 조례 / 제2조(유치원운영위원회 및 학교운영위원회의 설치 등)",
                "lwrdNm": "부산광역시 공립 유치원 및 학교 운영위원회 설치ㆍ운영에 관한 조례",
                "lwrdUrl": "http://law.go.kr/법령/부산광역시 공립 유치원 및 학교 운영위원회 설치ㆍ운영에 관한 조례"
            }
        ],
        "subjList": [] // 문서와 실측 response가 다른 부분.
    },
    "resultDebug": "2026-07-30 19:10:40, eapi11"
}
```
