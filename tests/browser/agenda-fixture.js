/* Fictional examples. Dates are relative to a supplied local test day. */
window.makeAgendaFixture = (today='2026-11-28') => {
  const day = n => {const d=new Date(today+'T12:00:00');d.setDate(d.getDate()+n);return [d.getFullYear(),String(d.getMonth()+1).padStart(2,'0'),String(d.getDate()).padStart(2,'0')].join('-');};
  const task=(id,title,due,status='offen',extra={})=>({id,child:'erika',title,due,status,source:'manuell',icon:'✅',published:day(-4),...extra});
  const tasks=[
    task('probe-overdue','Busfahrt bezahlen',day(-2),'offen',{icon:'💶',type:'zahlung',amount:12.5,amount_text:'12,50 €',details:'Busfahrt zum Museum. Betrag mit der Klassenleitung abstimmen.'}),
    task('probe-today','Einverständnis für den Ausflug unterschreiben',today,'in_arbeit',{icon:'✍️',type:'unterschrift',comment:'Formular liegt bereit'}),
    task('probe-tomorrow','Sportsachen mitgeben',day(1),'offen',{icon:'🎒',type:'mitbringen'}),
    task('probe-undated','Frage zum Elternabend notieren',null),
    task('probe-later','Anmeldung für die Projektwoche abgeben',day(20),'offen',{icon:'↩️',type:'rueckmeldung'}),
    task('probe-done','Schwimmformular zurückgegeben',day(-1),'erledigt',{completed:today+'T09:00:00+01:00',icon:'✍️',type:'unterschrift'})
  ];
  const events=[
    // The first two rows deliberately duplicate task deadlines in the old cards.
    {uid:'deadline-overdue',task_id:'probe-overdue',title:'Busfahrt bezahlen',category:'frist_zahlung',date:day(-4),until:day(-2),icon:'💶'},
    {uid:'deadline-today',task_id:'probe-today',title:'Einverständnis für den Ausflug unterschreiben',category:'frist_unterschrift',date:day(-3),until:today,icon:'✍️'},
    {uid:'probe-evening',title:'Elternabend der 5. Klassen',category:'termin',date:today,time:'18:30',time_end:'20:00',location:'Aula',icon:'📅',hover:'Jahresplanung und Fragen an die Klassenleitung.'},
    {uid:'probe-exam',title:'Schulaufgabe Englisch',category:'schulaufgabe',date:day(2),time:'08:10',time_end:'08:55',icon:'📝',hover:'Units 1 und 2; Vokabeln und kurze Texte.'},
    {uid:'probe-trip',title:'Ausflug ins Museum',category:'termin',date:day(5),time:'08:00',time_end:'13:00',location:'Treffpunkt Schulhof',icon:'📅',hover:'Brotzeit und Trinkflasche mitbringen.'},
    {uid:'probe-hidden',title:'Information zur offenen Sprechstunde',category:'portal',date:day(3),archived:true,icon:'🏫',hover:'Für diesen Termin ist keine Teilnahme vorgesehen.'}
  ];
  return {today,children:[{key:'erika',name:'Erika',classname:'5a',school:'Demo-Gymnasium',ampel:'gelb',tasks,events,items:[],unread:0,timetable:[],substitutions:{available:true,days:[]}}],legend:{termin:['📅','Termin'],schulaufgabe:['📝','Schulaufgabe'],portal:['🏫','Schultermin']}};
};
/* Fictional family, independent of the Home Assistant backend. */
window.makeSchoolDashboardFixture = () => {
  const fixture=makeAgendaFixture();
  const erika=fixture.children[0];
  const max=structuredClone(erika);
  max.key='max';max.name='Max';max.classname='8b';max.ampel='gruen';
  max.tasks=[
    {id:'max-book',child:'max',title:'Lektüre für Deutsch besorgen',due:'2026-11-30',status:'offen',source:'manuell',type:'mitbringen',icon:'📚',details:'Die Klassenlektüre soll am Montag dabei sein.'},
    {id:'max-trip',child:'max',title:'Anmeldung zur Skifahrt abgeben',due:'2026-12-02',status:'in_arbeit',source:'manuell',type:'rueckmeldung',icon:'↩️',comment:'Unterschrift fehlt noch'},
    {id:'max-done',child:'max',title:'Materialgeld überwiesen',due:'2026-11-27',status:'erledigt',source:'manuell',type:'zahlung',icon:'💶'}
  ];
  max.events=[
    {uid:'max-exam',title:'Schulaufgabe Mathematik',category:'schulaufgabe',subject:'Mathe',date:'2026-12-02',time:'08:00',time_end:'08:45',icon:'📝',hover:'Lineare Gleichungen und Prozentrechnung.'},
    {uid:'max-sport',title:'Basketball-Turnier',category:'termin',date:'2026-12-04',time:'13:20',time_end:'15:00',location:'Sporthalle',icon:'🏀',hover:'Sportsachen und eine Trinkflasche mitnehmen.'},
    {uid:'max-deadline',task_id:'max-trip',title:'Anmeldung zur Skifahrt abgeben',category:'frist_rueckmeldung',date:'2026-11-25',until:'2026-12-02',icon:'↩️'}
  ];
  erika.events.find(e=>e.uid==='probe-exam').subject='Engl.';
  const times=[['08:00','08:45'],['08:45','09:30'],['09:50','10:35'],['10:35','11:20'],['11:45','12:30'],['12:30','13:15'],['13:20','14:05']];
  const plans={erika:[['Bio','Bio','Chemie','Chemie','Gesch.','Gesch.','Franz.'],['Info','Info','Sport','Sport','Engl.','Franz.','Deutsch'],['Mathe','Mathe','Physik','Physik','Engl.','Engl.','Latein'],['Reli','Reli','Physik','Physik','Musik','Musik','BO'],['Franz.','Franz.','Mathe','Mathe','Deutsch','Deutsch']],max:[['Deutsch','Deutsch','Mathe','Mathe','Sport','Sport'],['Engl.','Engl.','Gesch.','Gesch.','Physik','Physik','Kunst'],['Mathe','Mathe','Bio','Bio','Franz.','Franz.','Musik'],['Chemie','Chemie','Deutsch','Deutsch','Info','Info'],['Engl.','Engl.','Geogr.','Geogr.','Sport','Sport','Kunst']]};
  fixture.children.push(max);
  for(const c of fixture.children){
    c.timetable=plans[c.key].flatMap((subjects,d)=>subjects.map((subject,i)=>({weekday:d+1,lesson:String(i+1),subject,start:times[i][0],end:times[i][1],room:subject==='Sport'?'TH1':String(c.key==='max'?208:115),teacher:'Demo-Lehrkraft'})));
    c.substitutions={available:true,stand:'28.11.2026 · 10:00',days:[{date:c.key==='erika'?'2026-12-01':'2026-12-03',entries:[c.key==='erika'?{lesson:'7',subject:'Deutsch',kind:'entfall',info:'Die 7. Stunde entfällt.'}:{lesson:'3',subject:'Deutsch',kind:'raum',room:'210',info:'Unterricht in Raum 210 statt 208.'}]}]};
    c.schedule_events=[];
    c.items=c.key==='erika'?[
      {uid:'erika-museum',title:'Unser Ausflug ins Museum',summary:'Treffpunkt am Schulhof, bitte Brotzeit und Trinkflasche mitgeben.',sender:'Klassenleitung 5a',sent:'2026-11-27T09:00:00',read:false,kind_label:'Mitteilung',text:'Liebe Eltern, wir besuchen am 3. Dezember gemeinsam das Museum. Treffpunkt ist um 8 Uhr auf dem Schulhof. Bitte geben Sie Ihrem Kind eine Brotzeit und eine Trinkflasche mit.',tasks:[],status:'offen'},
      {uid:'erika-advent',title:'Advent in der Schule',summary:'Gemeinsames Singen am Freitag in der Aula.',sender:'Schulleitung',sent:'2026-11-26T12:00:00',read:true,kind_label:'Information',text:'Am Freitag findet das gemeinsame Adventssingen in der Aula statt. Wir freuen uns auf eine schöne gemeinsame Zeit.',tasks:[],status:'offen'}
    ]:[
      {uid:'max-ski',title:'Informationen zur Skifahrt',summary:'Anmeldung bitte bis Mittwoch abgeben.',sender:'Klassenleitung 8b',sent:'2026-11-27T11:00:00',read:false,kind_label:'Mitteilung',text:'Liebe Eltern, die Anmeldung zur Skifahrt ist bis Mittwoch möglich. Bitte geben Sie das unterschriebene Formular über Ihr Kind zurück.',tasks:[],status:'offen'},
      {uid:'max-library',title:'Neue Lektüre im Deutschunterricht',summary:'Ab Montag arbeiten wir mit der neuen Klassenlektüre.',sender:'Deutschlehrkraft',sent:'2026-11-26T10:00:00',read:false,kind_label:'Mitteilung',text:'Bitte bringen Sie die besprochene Klassenlektüre ab Montag mit in den Unterricht.',tasks:[],status:'offen'}
    ];
    c.unread=c.items.filter(i=>!i.read).length;
    for(const t of c.tasks)t.days=t.due?Math.round((new Date(t.due+'T12:00:00')-new Date(fixture.today+'T12:00:00'))/86400000):null;
  }
  return fixture;
};
