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
      <td colspan="3">OpenProposalService</td>
    </tr>
    <tr>
      <th>API명(국문)</th>
      <td colspan="3">공개제안조회서비스</td>
    </tr>
    <tr>
      <th>API 설명</th>
      <td colspan="3">공개제안 데이터를 공개 · 개방하여 공공 · 민간의 행정 연구 등에서 다양하게 활용 될 수 있도록 제공되는 서비스</td>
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
      <td colspan="3">http://apis.data.go.kr/1140100/OpenProposalService2</td>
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
      <td>2020-02-03</td>
      <th>서비스 배포일</th>
      <td>2020-02-03</td>
    </tr>
    <tr>
      <th>서비스 이력</th>
      <td colspan="3">2020-02-03 : 서비스 시작</td>
    </tr>
    <tr>
      <th>메시지 교환유형</th>
      <td colspan="3">[O] Request-Response [ ] Publish-Subscribe<br>[ ] Fire-and-Forgot [ ] Notification</td>
    </tr>
    <tr>
      <th>서비스 제공자</th>
      <td colspan="3">김남행 / 국민권익위원회 / 044-200-7275/nhkim45@korea.kr</td>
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
| 1 | 공개제안조회서비스 | OpenProposalList | 공개제안 목록 조회 |
| 2 | 공개제안조회서비스 | OpenProposalItem | 공개제안 항목 조회 |

#### 다. 상세기능내역

##### 1) [공개제안 목록 조회] 상세기능명세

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
      <td colspan="3">공개제안 목록 조회</td>
    </tr>
    <tr>
      <th>상세기능 설명</th>
      <td colspan="3">공개제안 목록을 분야선택, 검색어, 검색구분, 등록일FROM , 등록일TO , 현재페이지 등을 조건으로 공개제안 목록을 조회하는 서비스<br>검색기간은 최대1년 (등록일FROM 과 등록일TO),<br>검색기간이 없으면 최근1년으로 설정됨</td>
    </tr>
    <tr>
      <th>Call Back URL</th>
      <td colspan="3">http://apis.data.go.kr/1140100/OpenProposalService2/OpenProposalList</td>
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
| serviceKey | 인증키 | 100 | 1 | 인증키<br>(URL Encode) | 공공데이터포털에서 발급받은 인증키 |
| keyword | 검색어 | 100 | 0 | 테스트 or 보건복지부 | 검색어 |
| searchType | 검색구분 | 10 | 0 | title or ancName | 제목=title<br>처리기관명=ancName |
| statusCode | 처리상태 | 8 | 0 | 10010004 | 1: 10010001(신청)<br>2: 10010002(심사)<br>3: 10010003(추진)<br>4: 10010004(완료) |
| regFrom | 등록일FROM | 8 | 0 | 20210101 | 검색시작일자<br>등록일FROM 등록일TO 최대1년 |
| regTo | 등록일TO | 8 | 0 | 20211231 | 검색종료일자<br>등록일FROM 등록일TO 최대1년 |
| firstIndex | 현재페이지 | 4 | 1 | 1 | 현재페이지번호 |
| recordCountPerPage | 페이지크기 | 3 | 1 | 10 | 페이지에 보여줄 목록의 개수<br>기본10 |

※ 항목구분 : 필수(1), 옵션(0)

###### c) 응답 메시지 명세

<table border="1" cellspacing="0" cellpadding="6">
  <thead>
    <tr>
      <th>항목명(영문)</th>
      <th>항목명(국문)</th>
      <th>항목크기</th>
      <th>항목구분</th>
      <th>샘플데이터</th>
      <th>항목설명</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td>resultCode</td>
      <td>결과코드</td>
      <td>10</td>
      <td>1</td>
      <td>S00</td>
      <td>결과코드</td>
    </tr>
    <tr>
      <td>resultMessage</td>
      <td>결과메세지</td>
      <td>50</td>
      <td>1</td>
      <td>42(건) 조회되었습니다</td>
      <td>결과메세지</td>
    </tr>
    <tr>
      <td>resultCount</td>
      <td>전체건수</td>
      <td>10</td>
      <td>0</td>
      <td>42</td>
      <td>전체건수</td>
    </tr>
    <tr>
      <td>resultList</td>
      <td></td>
      <td></td>
      <td>0..N</td>
      <td></td>
      <td>List형</td>
    </tr>
    <tr>
      <td><div style="margin-left: 2em;">petiNo</div></td>
      <td>신청번호</td>
      <td>16</td>
      <td>1</td>
      <td>1AB-2105-0009418</td>
      <td>공개제안신청번호</td>
    </tr>
    <tr>
      <td><div style="margin-left: 2em;">title</div></td>
      <td>제목</td>
      <td>100</td>
      <td>1</td>
      <td>공유 킥보드 공유</td>
      <td>제목</td>
    </tr>
    <tr>
      <td><div style="margin-left: 2em;">ancName</div></td>
      <td>처리기관명</td>
      <td>50</td>
      <td>1</td>
      <td>국토교통부</td>
      <td>처리기관명</td>
    </tr>
    <tr>
      <td><div style="margin-left: 2em;">regDate</div></td>
      <td>신청일</td>
      <td>16</td>
      <td>1</td>
      <td>2021.05.26. 10:47:31</td>
      <td>신청일</td>
    </tr>
    <tr>
      <td><div style="margin-left: 2em;">statusName</div></td>
      <td>추진상황</td>
      <td>10</td>
      <td>1</td>
      <td>답변완료</td>
      <td>추진상황</td>
    </tr>
    <tr>
      <td><div style="margin-left: 2em;">statusCode</div></td>
      <td>처리상태</td>
      <td>8</td>
      <td>1</td>
      <td>10010004</td>
      <td>처리상태</td>
    </tr>
  </tbody>
</table>

※ 항목구분 : 필수(1), 옵션(0)

###### d) 요청/응답 메시지 예제

**요청메시지**

```text
http://apis.data.go.kr/1140100/OpenProposalService2/OpenProposalList?serviceKey=인증키(URL-Encode)&firstIndex=1&recordCountPerPage=10
```

**응답메시지**

JSON DATA

```text
{"resultCode":"S00",
"resultMessage":"42(건) 조회되었습니다.",
"resultCount":"42",
"resultList :[{ "petiNo":"1AB-2105-0009418",
"title":" 공유 킥보드 공유 전기자전거 ..",
"regDate":"2021.05.26. 10:47:31",
"statusName":"답변완료",
"statusCode":"10010004",
"ancName":"국토교통부"
}]
}
```

##### 2) [공개제안 항목 조회] 상세기능명세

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
      <td colspan="3">공개제안 항목 조회</td>
    </tr>
    <tr>
      <th>상세기능 설명</th>
      <td colspan="3">공개제안 항목을 조회하기 위해 신청번호를 조건으로 공개제안 항목을 조회하는 서비스</td>
    </tr>
    <tr>
      <th>Call Back URL</th>
      <td colspan="3">http://apis.data.go.kr/1140100/OpenProposalService2/OpenProposalItem</td>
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
| serviceKey | 인증키 | 100 | 1 | 인증키<br>(URL Encode) | 공공데이터포털에서 발급받은 인증키 |
| petiNo | 신청번호 | 20 | 1 | 1AB-2105-0009418 | 공개제안신청번호 |

※ 항목구분 : 필수(1), 옵션(0), 1건 이상 복수건(1..n), 0건 또는 복수건(0..n)

###### c) 응답 메시지 명세

<table border="1" cellspacing="0" cellpadding="6">
  <thead>
    <tr>
      <th>항목명(영문)</th>
      <th>항목명(국문)</th>
      <th>항목크기</th>
      <th>항목구분</th>
      <th>샘플데이터</th>
      <th>항목설명</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td>resultCode</td>
      <td>결과코드</td>
      <td>10</td>
      <td>1</td>
      <td>S00</td>
      <td>결과코드</td>
    </tr>
    <tr>
      <td>resultMessage</td>
      <td>결과메세지</td>
      <td>50</td>
      <td>1</td>
      <td>1(건) 조회되었습니다</td>
      <td>결과메세지</td>
    </tr>
    <tr>
      <td>resultData</td>
      <td></td>
      <td></td>
      <td></td>
      <td></td>
      <td></td>
    </tr>
    <tr>
      <td><div style="margin-left: 2em;">petiNo</div></td>
      <td>신청번호</td>
      <td>20</td>
      <td>1</td>
      <td>1AB-2105-0009418</td>
      <td>공개제안신청번호</td>
    </tr>
    <tr>
      <td><div style="margin-left: 2em;">title</div></td>
      <td>제목</td>
      <td>100</td>
      <td>1</td>
      <td>공개제안 제목</td>
      <td>제목</td>
    </tr>
    <tr>
      <td><div style="margin-left: 2em;">content</div></td>
      <td>내용</td>
      <td>CLOB</td>
      <td>1</td>
      <td>공개제안 내용</td>
      <td>공개제안 내용</td>
    </tr>
    <tr>
      <td><div style="margin-left: 2em;">regDate</div></td>
      <td>신청일</td>
      <td>16</td>
      <td>1</td>
      <td>2013.05.30. 10:54:55</td>
      <td>신청일</td>
    </tr>
    <tr>
      <td><div style="margin-left: 2em;">ancName</div></td>
      <td>담당기관명</td>
      <td>50</td>
      <td>1</td>
      <td>경기도</td>
      <td>기관명</td>
    </tr>
    <tr>
      <td><div style="margin-left: 2em;">ancCode</div></td>
      <td>기관코드</td>
      <td>7</td>
      <td>1</td>
      <td>1721000</td>
      <td>기관코드</td>
    </tr>
    <tr>
      <td><div style="margin-left: 2em;">peterName</div></td>
      <td>신청인명</td>
      <td>100</td>
      <td>0</td>
      <td>홍길동</td>
      <td>신청인명</td>
    </tr>
    <tr>
      <td><div style="margin-left: 2em;">summary</div></td>
      <td>개요</td>
      <td>4000</td>
      <td>0</td>
      <td>0</td>
      <td>개요</td>
    </tr>
    <tr>
      <td><div style="margin-left: 2em;">improveIdea</div></td>
      <td>개선방안</td>
      <td>4000</td>
      <td>0</td>
      <td>0</td>
      <td>개선방안</td>
    </tr>
    <tr>
      <td><div style="margin-left: 2em;">effect</div></td>
      <td>기대효과</td>
      <td>4000</td>
      <td>0</td>
      <td>0</td>
      <td>기대효과</td>
    </tr>
    <tr>
      <td><div style="margin-left: 2em;">contribution</div></td>
      <td>기여도</td>
      <td>4</td>
      <td>0</td>
      <td>100</td>
      <td>기여도</td>
    </tr>
    <tr>
      <td><div style="margin-left: 2em;">recomCnt</div></td>
      <td>추천수</td>
      <td>10</td>
      <td>0</td>
      <td>0</td>
      <td>추천수</td>
    </tr>
    <tr>
      <td><div style="margin-left: 2em;">ancMainYN</div></td>
      <td>주무부처여부</td>
      <td>1</td>
      <td>0</td>
      <td>Y</td>
      <td>주무부처여부</td>
    </tr>
    <tr>
      <td><div style="margin-left: 2em;">petiStatus</div></td>
      <td>진행상태</td>
      <td>8</td>
      <td>0</td>
      <td>10010004</td>
      <td>진행상태</td>
    </tr>
    <tr>
      <td><div style="margin-left: 2em;">secStatus</div></td>
      <td>업무처리상태</td>
      <td>8</td>
      <td>0</td>
      <td>1A030017</td>
      <td>업무처리상태</td>
    </tr>
    <tr>
      <td><div style="margin-left: 2em;">instRcptSn</div></td>
      <td>기관접수일련번호</td>
      <td>20</td>
      <td>0</td>
      <td>200322452</td>
      <td>기관접수일련번호</td>
    </tr>
    <tr>
      <td><div style="margin-left: 2em;">fileList</div></td>
      <td>첨부리스트</td>
      <td></td>
      <td>0…N</td>
      <td></td>
      <td>List형</td>
    </tr>
    <tr>
      <td><div style="margin-left: 4em;">atchFileId</div></td>
      <td>첨부파일ID</td>
      <td>20</td>
      <td>0</td>
      <td>20210901112152617278</td>
      <td>첨부파일ID</td>
    </tr>
    <tr>
      <td><div style="margin-left: 4em;">atchFileGrpId</div></td>
      <td>첨부파일그룹 ID</td>
      <td>20</td>
      <td>0</td>
      <td>20210901112152624985</td>
      <td>첨부파일그룹ID</td>
    </tr>
    <tr>
      <td><div style="margin-left: 4em;">orglFileNm</div></td>
      <td>원본파일명</td>
      <td>500</td>
      <td>0</td>
      <td>민간건설공사.hwp</td>
      <td>원본파일명</td>
    </tr>
    <tr>
      <td><div style="margin-left: 4em;">filePath</div></td>
      <td>다운로드경로</td>
      <td>500</td>
      <td>0</td>
      <td>http://www.epeople.go.kr/</td>
      <td>다운로드경로</td>
    </tr>
    <tr>
      <td><div style="margin-left: 2em;">answerList</div></td>
      <td>신청답변리스트</td>
      <td></td>
      <td>0…N</td>
      <td></td>
      <td>List형</td>
    </tr>
    <tr>
      <td><div style="margin-left: 4em;">ansSeqNo</div></td>
      <td>답변일련번호</td>
      <td>12</td>
      <td>0</td>
      <td>1</td>
      <td>답변일련번호</td>
    </tr>
    <tr>
      <td><div style="margin-left: 4em;">ansContent</div></td>
      <td>답변내용</td>
      <td></td>
      <td>0</td>
      <td>답변내용</td>
      <td>답변내용</td>
    </tr>
    <tr>
      <td><div style="margin-left: 4em;">ancCode</div></td>
      <td>기관코드</td>
      <td>7</td>
      <td>0</td>
      <td>1721000</td>
      <td>기관코드</td>
    </tr>
    <tr>
      <td><div style="margin-left: 4em;">ancName</div></td>
      <td>기관명</td>
      <td>50</td>
      <td>0</td>
      <td>경기도</td>
      <td>기관명</td>
    </tr>
    <tr>
      <td><div style="margin-left: 4em;">ansRegDate</div></td>
      <td>작성일</td>
      <td>16</td>
      <td>0</td>
      <td>2013.06.19. 19:08:43</td>
      <td>작성일</td>
    </tr>
  </tbody>
</table>

※ 항목구분 : 필수(1), 옵션(0), 1건 이상 복수건(1..n), 0건 또는 복수건(0..n)

###### d) 요청/응답 메시지 예제

**요청메시지**

```text
http://apis.data.go.kr/1140100/OpenProposalService2/OpenProposalItem?serviceKey=인증키(URL-Encode)&petiNo=신청번호
```

**응답메시지**

JSON DATA

```text
{
"resultCode":"S00",
"resultMessage":"1(건) 조회되었습니다.",
"resultData":{
"petiNo":"1AB-2105-0009418",
"title":"하남교산지구 대토리츠 영업인가 전 특례등록",
"content":"원주민 재정착을 위해 토지주에게 개발혜택의 장점이 있어",
"regDate":"2022.04.11. 16:56:19",
"ancName":"국토교통부",
"ancCode":"1613000",
"peterName":"홍길동",
"summary":null,
"improveIdea":"하남교산 공공주택지구 내 대토리츠설립 후 특례등록을 하려고 하는데, LH로부터 대토공급확인서를 발급 받아야 한다고 합니다.",
"contribution":null,
"recomCnt":null,
"ancMainYN":"Y",
"petiStatus":"10010001",
"secStatus":"1A030020",
"instRcptSn":"200504268",
"fileList":
[{"atchFileId":"20220411165616839445","atchFileGrpId":"20220411165616849539",
"orglFileNm":"하남교산신도시 리츠법인.hwp",
"filePath":""}],
"answerList":null}
}
```

## 2. OpenAPI 에러 코드정리

| 에러코드 | 에러메시지 | 설명 |
|---|---|---|
| S00 | OK | 정상 |
| E03 | NO_CONTENT | 조회 데이터 없음 |
| E10 | BAD_REQUEST | 잘못된 요청 및 파라미터 에러 |
