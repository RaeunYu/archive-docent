# 공공데이터 오픈API 활용가이드

## 목차

목차에 표시하도록 설정한 단락 스타일을 사용하지 않고 있기 때문에 목차가 비어 있습니다.

## 1. 서비스 명세

### 1.1 공공데이터 오픈API 조회 서비스

#### 가. API 서비스 개요

<table border="1" cellspacing="0" cellpadding="6">
  <tbody>
    <tr>
      <th rowspan="3">API 서비스 정보</th>
      <th>API명(영문)</th>
      <td colspan="3">CivilPolicyQnaService</td>
    </tr>
    <tr>
      <th>API명(국문)</th>
      <td colspan="3">민원정책 질의응답 조회서비스</td>
    </tr>
    <tr>
      <th>API 설명</th>
      <td colspan="3">민원정책 질의응답 데이터를 공개 · 개방하여 공공 · 민간의 행정 연구 등에서 다양하게 활용 될 수 있도록 제공되는 서비스</td>
    </tr>
    <tr>
      <th rowspan="5">API 서비스 보안적용 기술 수준</th>
      <th>서비스 인증/권한</th>
      <td colspan="3">[O] serviceKey [ ] 인증서 (GPKI/NPKI)<br>[ ] Basic (ID/PW) [ ] 없음</td>
    </tr>
    <tr>
      <th>메시지 레벨 암호화</th>
      <td colspan="3">[ ] 전자서명 [ ] 암호화 [O] 없음</td>
    </tr>
    <tr>
      <th>전송 레벨 암호화</th>
      <td colspan="3">[ ] SSL [O] 없음<br>(게이트웨이는 SSL을 지원하지 않습니다.)</td>
    </tr>
    <tr>
      <th>인터페이스 표준</th>
      <td colspan="3">[ ] SOAP 1.2<br>(RPC-Encoded, Document Literal, Document Literal Wrapped)<br>[O] REST (GET)<br>[ ] RSS 1.0 [ ] RSS 2.0 [ ] Atom 1.0 [ ] 기타</td>
    </tr>
    <tr>
      <th>교환 데이터 표준<br>(중복선택가능)</th>
      <td colspan="3">[ ] XML [O] JSON [ ] MIME [ ] MTOM</td>
    </tr>
    <tr>
      <th rowspan="8">API 서비스 배포정보</th>
      <th>서비스 URL</th>
      <td colspan="3">http://apis.data.go.kr/1140100/CivilPolicyQnaService</td>
    </tr>
    <tr>
      <th>서비스 명세 URL<br>(WSDL 또는 WADL)</th>
      <td colspan="3">N/A</td>
    </tr>
    <tr>
      <th>서비스 버전</th>
      <td colspan="3">1.0</td>
    </tr>
    <tr>
      <th>서비스 시작일</th>
      <td>2020-12-16</td>
      <th>서비스 배포일</th>
      <td>2020-12-16</td>
    </tr>
    <tr>
      <th>서비스 이력</th>
      <td colspan="3">2020-12-16 : 서비스 시작</td>
    </tr>
    <tr>
      <th>메시지 교환유형</th>
      <td colspan="3">[O] Request-Response [ ] Publish-Subscribe<br>[ ] Fire-and-Forgot [ ] Notification</td>
    </tr>
    <tr>
      <th>서비스 제공자</th>
      <td colspan="3">조경환 / 국민권익위원회 / 044-200-7275 /</td>
    </tr>
    <tr>
      <th>데이터 갱신주기</th>
      <td colspan="3">1일</td>
    </tr>
  </tbody>
</table>

#### 나. 상세기능 목록

| 번호 | API명(국문) | 상세기능명(영문) | 상세기능명(국문) |
|---:|---|---|---|
| 1 | 민원정책 질의응답 조회서비스 | PolicyQnaList | 민원정책 질의응답 목록 조회 |
| 2 | 민원정책 질의응답 조회서비스 | PolicyQnaItem | 민원정책 질의응답 항목 조회 |

#### 다. 상세기능내역

##### 1) [공모제안 목록 조회] 상세기능명세

###### a) 상세기능정보

<table border="1" cellspacing="0" cellpadding="6">
  <tbody>
    <tr>
      <th>상세기능 번호</th>
      <td>1</td>
      <th>상세기능 유형</th>
      <td>조회 (목록)</td>
    </tr>
    <tr>
      <th>상세기능명(국문)</th>
      <td colspan="3">민원정책 질의응답 목록 조회</td>
    </tr>
    <tr>
      <th>상세기능 설명</th>
      <td colspan="3">민원정책 질의응답 목록을 날짜구분,등록일,현재페이지 등을 조건으로 민원정책 질의응답 목록을 조회하는 서비스</td>
    </tr>
    <tr>
      <th>Call Back URL</th>
      <td colspan="3">http://apis.data.go.kr/1140100/CivilPolicyQnaService/PolicyQnaList</td>
    </tr>
    <tr>
      <th>최대 메시지 사이즈</th>
      <td colspan="3">[4000] byte</td>
    </tr>
    <tr>
      <th>평균 응답 시간</th>
      <td>[500] ms</td>
      <th>초당 최대 트랙잭션</th>
      <td>[30] tps</td>
    </tr>
  </tbody>
</table>

###### b) 요청 메시지 명세

| 항목명(영문) | 항목명(국문) | 항목크기 | 항목구분 | 샘플데이터 | 항목설명 |
|---|---|---:|---:|---|---|
| serviceKey | 인증키 | 100 | 1 | 인증키(URL Encode) | 공공데이터포털에서 받은 인증키 |
| firstIndex | 페이지 번호 | 4 | 1 | 1 | 페이지번호 |
| recordCountPerPage | 한 페이지 결과 수 | 3 | 1 | 10 | 한 페이지 결과 수, 기본10 |
| type | 분야 | 1 | 0 | 1 | 1:민원, 2:정책, 3:민원+정책 |
| keyword | 검색어 | 100 | 0 | 국세청 | 검색어 |
| searchType | 검색구분 | 10 | 0 | 1 | 1: 제목, 2: 내용 |
| regFrom | 등록일FROM | 8 | 0 | 20201101 | 검색시작일자, yyyyMMdd |
| regTo | 등록일TO | 8 | 0 | 20201109 | 검색종료일자, yyyyMMdd |

※ 항목구분 : 필수(1), 옵션(0)

###### c) 응답 메시지 명세

| 항목명(영문) | 항목명(국문) | 항목크기 | 항목구분 | 샘플데이터 | 항목설명 |
|---|---|---:|---:|---|---|
| resultCode | 결과코드 | 10 | 1 | S00 | 결과코드 |
| resultMessage | 결과메시지 | 50 | 1 | 42(건) 조회되었습니다 | 결과메시지 |
| resultCount | 전체건수 | 10 | 0 | 42 | 전체건수 |
| faqNo | FAQ번호 | 16 | 1 | 426849 | FAQ번호 |
| title | 제목 | 200 | 1 | 외국인 세금 상담 | 제목 |
| ancName | 처리기관명 | 100 | 1 | 국세청 | 처리기관명 |
| ancCode | 처리기관코드 | 7 | 1 | 1210000 | 처리기관코드 |
| regDate | 신청일시 | 16 | 1 | 20201109174438 | 신청일시 |
| dutySctnNm | 업무구분명 | 8 | 1 | tqapttn | tqapttn:민원,<br>tqaplcy:정책 |

※ 항목구분 : 필수(1), 옵션(0)

###### d) 요청/응답 메시지 예제

**요청메시지**

```text
http://apis.data.go.kr/1140100/CivilPolicyQnaService/PolicyQnaList?serviceKey=인증키(URL-Encode)&firstIndex=1&recordCountPerPage=10
```

**응답메시지**

JSON DATA

```text
{"resultCode":"S00","resultMessage":"1(건) 조회되었습니다.",
"resultCount":"16962",
"resultList":[
{"dutySctnNm":"tqapttn","ancCode":"1210000","ancName":"국세청","regDate":"20260826170430","title":"송달장소 변경 및 전자로 받는법","faqNo":"6916288"}],"resultDebug":"2026-07-30 19:10:43, iapi11"}
```

##### 2) [공모제안 항목 조회] 상세기능명세

###### a) 상세기능정보

<table border="1" cellspacing="0" cellpadding="6">
  <tbody>
    <tr>
      <th>상세기능 번호</th>
      <td>2</td>
      <th>상세기능 유형</th>
      <td>조회 (항목)</td>
    </tr>
    <tr>
      <th>상세기능명(국문)</th>
      <td colspan="3">민원정책 질의응답 항목 조회</td>
    </tr>
    <tr>
      <th>상세기능 설명</th>
      <td colspan="3">민원정책 질의응답 항목을 조회하기 위해 신청번호를 조건으로 민원정책 질의응답 항목을 조회하는 서비스</td>
    </tr>
    <tr>
      <th>Call Back URL</th>
      <td colspan="3">http://apis.data.go.kr/1140100/CivilPolicyQnaService/PolicyQnaItem</td>
    </tr>
    <tr>
      <th>최대 메시지 사이즈</th>
      <td colspan="3">[4000] byte</td>
    </tr>
    <tr>
      <th>평균 응답 시간</th>
      <td>[500] ms</td>
      <th>초당 최대 트랙잭션</th>
      <td>[30] tps</td>
    </tr>
  </tbody>
</table>

###### b) 요청 메시지 명세

| 항목명(영문) | 항목명(국문) | 항목크기 | 항목구분 | 샘플데이터 | 항목설명 |
|---|---|---:|---:|---|---|
| serviceKey | 인증키 | 100 | 1 | 인증키(URL Encode) | 공공데이터포털에서 받은 인증키 |
| faqNo | FAQ번호 | 16 | 1 | 426849 | FAQ번호 |
| dutySctnNm | 업무구분명 | 8 | 1 | tqapttn | tqapttn:민원, tqaplcy:정책 |

※ 항목구분 : 필수(1), 옵션(0), 1건 이상 복수건(1..n), 0건 또는 복수건(0..n)

###### c) 응답 메시지 명세

| 항목명(영문) | 항목명(국문) | 항목크기 | 항목구분 | 샘플데이터 | 항목설명 |
|---|---|---:|---:|---|---|
| resultCode | 결과코드 | 10 | 1 | S00 | 결과코드 |
| resultMessage | 결과메시지 | 50 | 1 | 1(건) 조회되었습니다 | 결과메시지 |
| faqNo | FAQ번호 | 16 | 1 | 426849 | FAQ번호 |
| dutySctnNm | 업무구분명 | 8 | 1 | tqapttn | tqapttn:민원,<br>tqaplcy:정책 |
| qnaTitl | 제목 | 200 | 1 | 클린주유소 설치기준이 무엇인가요? | 제목 |
| qstnCntnCl | 질의내용 | 10000 | 1 | 클린주유소 설치기준에 대해 알려주세요 | 질의 내용,<br>CLOB |
| ansCntnCl | 답변내용 | 10000 | 1 | 클린주유소 설치기준에는 이중벽탱크, 이중배관등이 있습니다 | 답변 내용,<br>CLOB |
| ancName | 담당기관명 | 100 | 0 | 부산광역시교육청 | 기관명 |
| deptName | 담당부서명 | 200 | 0 | 부산광역시교육청 부산광역시 남부교육지원청 행정지원국 시설과 | 부서전체명 |
| regDate | 신청일 | 8 | 0 | 20201009 | 신청일,<br>yyyyMMdd |
| ancCode | 기관코드 | 7 | 0 | 7150000 | 기관코드 |
| deptCode | 부서코드 | 7 | 0 | 7181216 | 부서코드 |
| fullName | 법령전체명 | 1000 | 0 | 설치•유지 및 안전관리에 관한 법률 시행령 / 제22조(소방안전관리자를 두어야 하는 특정 소방대상물) | 법령전체명 |
| lwrdNm | 법령명 | 500 | 0 | 소방시설 설치•유지 및 안전관리에 관한 법률 시행령 | 법령명 |
| subjectNo | 토픽번호 | 10 | 0 | 1437 | 토픽번호 |
| subjectName | 토픽명 | 200 | 0 | 토픽명 | 토픽명 |
| subjectCont | 토픽내용 | 10000 | 0 | 토픽내용 | 토픽내용, CLOB |

※ 항목구분 : 필수(1), 옵션(0), 1건 이상 복수건(1..n), 0건 또는 복수건(0..n)

###### d) 요청/응답 메시지 예제

**요청메시지**

```text
http://apis.data.go.kr/1140100/PublicProposalService2/PublicProposalItem?serviceKey=인증키(URL-Encode)&faqNo=FAQ번호
```

**응답메시지**

JSON DATA

```text
{"resultCode":"S00","resultMessage":"1(건) 조회되었습니다.","resultData":
{"faqNo":"6916288","dutySctnNm":"tqapttn","qnaTitl":"송달장소 변경 및 전자로 받는법","qstnCntnCl":"집에 사람이 없어서 사업장으로 우편물 배송하거나 아니면 휴대폰으로 고지서 받아보고 싶은데 신청 방법이 어떻게 될까요? 세무서 방문할 시간은 없어서 인터넷으로 신청하고 싶습니다.","ansCntnCl":"안녕하십니까? 항상 국세행정에 대한 관심과 협조에 감사드립니다.&lt;br /&gt;\n&lt;br /&gt;\n귀하의 민원은 우편물 송달장소 변경신청 또는 전자고지 인터넷을 통한 신청방법에 대한 문의로 확인됩니다. 귀하께서 문의주신 내용에 대해 다음과 같이 답변 드립니다.&lt;br /&gt;\n&lt;br /&gt;\n세무서를 직접 방문하지 않고, 국세청 홈페이지 홈택스(www.hometax.go.kr)를 통해 송달장소 변경 신청 및 전자고지 신청이 가능합니다.&lt;br /&gt;\n&lt;br /&gt;\n우편물 송달장소 변경 신청 방법은, &quot;홈택스(www.hometax.go.kr) &gt; 로그인 &gt; 증명, 등록, 신청, 사업장현황 &gt; 세금관련 신청, 신고 공통분야 &gt; 송달장소 신고/변경 신고&quot;를 통해 가능하며,&lt;br /&gt;\n우편물 전자고지 신청방법은,&nbsp;&quot;홈택스(www.hometax.go.kr) &gt; 로그인 &gt; 납부, 고지, 환급 &gt; 고지 &gt; 전자고지(송달) 신청 및 해지&quot;를 통해 가능합니다.&nbsp;&lt;br /&gt;\n&lt;br /&gt;\n앞으로도 국세행정에 대한 지속적인 관심과 협조를 보내주시기 바라며, 기타 추가로 궁금하신 사항이 있으시면 국세청 국세상담센터(국번없이 126) 또는 국세청 홈페이지를 이용하시면 많은 도움이 되실 것입니다. 민원인께 항상 건강과 행복이 함께 하시길 기원합니다. 감사합니다.","ancName":"국세청","deptName":"국세청 대구지방국세청 경주세무서 납세자보호담당관","regDate":"20260826","ancCode":"1210000","deptCode":"1212810","lawList":
[{"fullName":"국세기본법 / 제9조(송달받을 장소의 신고)","lwrdNm":"국세기본법","lwrdUrl":"http://law.go.kr/법령/국세기본법"}],"subjList":null},"resultDebug":"2026-07-30 19:10:43, iapi21"}
{"atchFileId":"20200302164136054056",
"atchFileGrpId":"20200226131918978613",
"orglFileNm":"포스터(칠곡군).pdf",
"filePath":"http://www.epeople.go.kr/?atchFileGrpId=20200226131918978613&atchFileId=20200302164136054056"}],
"answerFileList":null},
"resultDebug":"2023-07-20 19:20:27, eapi22"}
}}
```

## 2. OpenAPI 에러 코드정리

| 에러코드 | 에러메시지 | 설명 |
|---|---|---|
| S00 | OK | 정상 |
| E03 | NO_CONTENT | 조회 데이터 없음 |
| E10 | BAD_REQUEST | 잘못된 요청 및 파라미터 에러 |
