// Parser tests for Schedule Builder. Run: node tests/parser.test.js
// Needs Playwright (any recent version). Loads index.html in a headless browser and calls the real parser.
// The app keeps its code in a block scope, so this script loads a temporary copy that exposes the parsers.
const {chromium}=require('playwright');const fs=require('fs'),path=require('path'),os=require('os');
const DAY=['Sun','Mon','Tue','Wed','Thu','Fri'],hm=m=>`${Math.floor(m/60)}:${String(m%60).padStart(2,'0')}`;
const sl=g=>g.map(s=>`${DAY[s.d]} ${hm(s.s)}-${hm(s.e)}`).join(', ');
const courses=r=>r.courses.map(c=>`${c.name} {${c.comps.map(p=>`${p.type}: ${p.groups.map(g=>sl(g.slots)+(g.lect?` (${g.lect})`:'')).join(' | ')}`).join('; ')}}`).join(' ')+` errs=${r.errs.length}`;
const fixed=r=>r.items.map(i=>`${i.name}@${sl([i])}`).join('; ')+` errs=${r.errs.length}`;
const C=(name,input,expect)=>({name,kind:'c',input,expect}),F=(name,input,expect)=>({name,kind:'f',input,expect});
const CASES=[
 C('1 Basic English','Calculus 1\nLecture: Sun 10-12, Tue 10-12 (Cohen) | Mon 14-16 (Levi)\nTutorial: Wed 8-9 | Thu 12-13',
   'Calculus 1 {Lecture: Sun 10:00-12:00, Tue 10:00-12:00 (Cohen) | Mon 14:00-16:00 (Levi); Tutorial: Wed 8:00-9:00 | Thu 12:00-13:00} errs=0'),
 C('2 Hebrew day letters','חדו״א 1\nהרצאה: א 10-12, ג 10-12 (כהן) | ב 14-16\nתרגול: ד 8-9',
   'חדו״א 1 {הרצאה: Sun 10:00-12:00, Tue 10:00-12:00 (כהן) | Mon 14:00-16:00; תרגול: Wed 8:00-9:00} errs=0'),
 C('3 Hebrew "יום" + full day names','סטטיסטיקה\nהרצאה: יום שני 10:00-12:00 | יום רביעי 14:00-16:00',
   'סטטיסטיקה {הרצאה: Mon 10:00-12:00 | Wed 14:00-16:00} errs=0'),
 C('4 Hebrew geresh variants','כלכלה\nהרצאה: א\' 10-12 | ב׳ 14-16 | יום ה\' 9-11',
   'כלכלה {הרצאה: Sun 10:00-12:00 | Mon 14:00-16:00 | Thu 9:00-11:00} errs=0'),
 C('5 12-hour times','Physics\nLecture: Mon 4pm-6pm | Tue 10am-12pm | Wed 11-1pm | Thu 9:30am-11:00am',
   'Physics {Lecture: Mon 16:00-18:00 | Tue 10:00-12:00 | Wed 11:00-13:00 | Thu 9:30-11:00} errs=0'),
 C('6 Dots, dashes, spaces','Chemistry\nLab: Thu 10.30 - 12.00 | Fri 9:15–10:45 | Sun 8—10',
   'Chemistry {Lab: Thu 10:30-12:00 | Fri 9:15-10:45 | Sun 8:00-10:00} errs=0'),
 C('7 "to" / "until" / "עד"','Biology\nLecture: Sunday 9 to 11 | Mon 14 until 16\nתרגול: שלישי 9 עד 11',
   'Biology {Lecture: Sun 9:00-11:00 | Mon 14:00-16:00; תרגול: Tue 9:00-11:00} errs=0'),
 C('8 Full and dotted day names','Economics\nLecture: Tues. 8-10 | Thursday 12-14 | Wed. 16-18',
   'Economics {Lecture: Tue 8:00-10:00 | Thu 12:00-14:00 | Wed 16:00-18:00} errs=0'),
 C('9 Mixed letter case','Data Structures\nLECTURE: MON 10-12 | wed 10-12 | fRi 8-10',
   'Data Structures {LECTURE: Mon 10:00-12:00 | Wed 10:00-12:00 | Fri 8:00-10:00} errs=0'),
 C('10 Windows line endings, tabs, blank lines','Algorithms  \r\n\r\n\tLecture:\tMon 10-12 | Tue 10-12\r\n\r\n\r\nOperating Systems\r\nLecture: Wed 10-12\r\n',
   'Algorithms {Lecture: Mon 10:00-12:00 | Tue 10:00-12:00} Operating Systems {Lecture: Wed 10:00-12:00} errs=0'),
 C('11 Bullets pasted from a portal','1. Linear Algebra\n• Lecture: Mon 10-12 | Tue 10-12\n- Tutorial: Wed 9-10',
   '1. Linear Algebra {Lecture: Mon 10:00-12:00 | Tue 10:00-12:00; Tutorial: Wed 9:00-10:00} errs=0'),
 C('12 "Group 1:" labels','Statistics\nLecture: Group 1: Sun 10-12 | Group 2: Mon 10-12',
   'Statistics {Lecture: Sun 10:00-12:00 | Mon 10:00-12:00} errs=0'),
 C('13 Lecturer titles, Hebrew and English','Marketing\nLecture: Sun 10-12 (Dr. Levi-Cohen) | Mon 10-12 (ד״ר כהן)',
   'Marketing {Lecture: Sun 10:00-12:00 (Dr. Levi-Cohen) | Mon 10:00-12:00 (ד״ר כהן)} errs=0'),
 C('14 Course name with a colon','Physics: Mechanics\nLecture: Mon 10-12\nTutorial: Tue 12-13',
   'Physics: Mechanics {Lecture: Mon 10:00-12:00; Tutorial: Tue 12:00-13:00} errs=0'),
 C('15 "&" and "and" between sessions','History\nLecture: Sun 10-12 & Tue 10-12 | Mon 14-16 and Wed 14-16',
   'History {Lecture: Sun 10:00-12:00, Tue 10:00-12:00 | Mon 14:00-16:00, Wed 14:00-16:00} errs=0'),
 C('16 Day without its own time (must warn)','Law\nLecture: Sun, Tue 10-12',
   'Law {Lecture: Tue 10:00-12:00} errs=1'),
 C('17 Time before day (portal export)','Accounting\nLecture: 10:00-12:00 Mon | 14:00-16:00 Wednesday',
   'Accounting {Lecture: Mon 10:00-12:00 | Wed 14:00-16:00} errs=0'),
 C('18 Hebrew time before day','חשבונאות\nהרצאה: 10:00-12:00 יום ב | 14:00-16:00 יום ד',
   'חשבונאות {הרצאה: Mon 10:00-12:00 | Wed 14:00-16:00} errs=0'),
 C('19 Impossible or reversed times (must reject)','Ethics\nLecture: Mon 25-27 | Tue 12-10',
   ' errs=2'),
 F('20 Fixed commitments, messy names','Work - Mon 9-17\nGym Tue 7pm-9pm\nPilates: Sun 19-21, Wed 19-21\nשחייה: ה 7-8\nShift: Thu 9-5',
   'Work@Mon 9:00-17:00; Gym@Tue 19:00-21:00; Pilates@Sun 19:00-21:00; Pilates@Wed 19:00-21:00; שחייה@Thu 7:00-8:00; Shift@Thu 9:00-17:00 errs=0'),
 C('21 Lecture and tutorial pinned in one group, a name for each','חקר ביצועים 2\nהרצאה+תרגול: ב 10-13 (מזרחי), ב 14-15 (דנה) | ה 9-12 (אברהם), ה 13-14 (יוסי)',
   'חקר ביצועים 2 {הרצאה+תרגול: Mon 10:00-13:00, Mon 14:00-15:00 (מזרחי, דנה) | Thu 9:00-12:00, Thu 13:00-14:00 (אברהם, יוסי)} errs=0'),
];
(async()=>{const file=process.argv[2]||path.join(__dirname,'..','index.html');
  const src=fs.readFileSync(file,'utf8'),k=src.lastIndexOf('}\n</script>');if(k<0)throw new Error('script block not found');
  const tmp=path.join(fs.mkdtempSync(path.join(os.tmpdir(),'sbt-')),'index.html');fs.writeFileSync(tmp,src.slice(0,k)+'window.__parser={parseCourses,parseFixed};\n'+src.slice(k));
  const b=await chromium.launch(),p=await b.newPage();await p.route(/fonts\./,r=>r.abort());await p.goto('file://'+tmp);
  let pass=0;for(const t of CASES){const r=await p.evaluate(([k,i])=>{const x=k==='c'?window.__parser.parseCourses(i):window.__parser.parseFixed(i);return JSON.parse(JSON.stringify(x))},[t.kind,t.input]);
    const got=t.kind==='c'?courses(r):fixed(r),ok=got===t.expect;pass+=ok;console.log(`${ok?'PASS':'FAIL'}  ${t.name}`+(ok?'':`\n      expected: ${t.expect}\n      got:      ${got}`))}
  console.log(`\n${pass}/${CASES.length} passed (${Math.round(pass/CASES.length*100)}%)`);await b.close();process.exitCode=pass===CASES.length?0:1})();
