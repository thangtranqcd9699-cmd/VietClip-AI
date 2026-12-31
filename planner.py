"""Exports that an approved AI client scheduled for later. Runs only while VietClip is open."""
import json, secrets, threading, time
from datetime import datetime, timedelta, timezone
from pathlib import Path

VIETNAM=timezone(timedelta(hours=7))
LATE=12*3600

def moment(text):
    """Read '2027-01-05 20:30' as Vietnam time, or an ISO time that carries its own offset."""
    try:value=datetime.fromisoformat(str(text).strip())
    except ValueError:raise ValueError('Ghi giờ theo dạng 2027-01-05 20:30, giờ Việt Nam.')
    if value.tzinfo is None:value=value.replace(tzinfo=VIETNAM)
    at=int(value.timestamp())
    if not time.time()+10<at<time.time()+366*86400:raise ValueError('Chọn giờ trong tương lai, tối đa một năm.')
    return at

def show(at):
    return datetime.fromtimestamp(at,VIETNAM).strftime('%Y-%m-%d %H:%M')

class Planner:
    def __init__(self,file,dispatch,check):
        self.file=Path(file)
        self.dispatch=dispatch
        self.check=check
        self.lock=threading.RLock()
        self.tasks=json.loads(self.file.read_text('utf8')) if self.file.exists() else []

    def save(self):
        tmp=self.file.with_suffix('.tmp')
        tmp.write_text(json.dumps(self.tasks,ensure_ascii=False),'utf8')
        tmp.replace(self.file)

    def add(self,args):
        job={k:args.get(k) for k in ('urls','voice','title','notes')}
        self.check(job)
        at=moment(args.get('at'))
        with self.lock:
            if sum(t['state']=='Chờ' for t in self.tasks)>=100:raise ValueError('Đã có 100 lịch đang chờ.')
            task=dict(uid=secrets.token_hex(8),at=at,args=job,state='Chờ')
            self.tasks=[*self.tasks,task][-300:]
            self.save()
        return dict(id=task['uid'],at=show(at))

    def cancel(self,uid):
        with self.lock:
            for t in self.tasks:
                if t['uid']==uid and t['state']=='Chờ':
                    t['state']='Đã hủy'
                    self.save()
                    return dict(cancelled=uid)
        raise ValueError('Lịch không còn chờ.')

    def summary(self):
        with self.lock:
            return [dict(id=t['uid'],at=show(t['at']),videos=len(t['args']['urls']),
                         title=t['args'].get('title') or '',state=t['state']) for t in self.tasks[-100:][::-1]]

    def tick(self):
        with self.lock:
            now=time.time()
            due=sorted((t for t in self.tasks if t['state']=='Chờ' and t['at']<=now),key=lambda t:t['at'])
            if not due:return
            task=due[0]
            if now-task['at']>LATE:
                task['state']='Lỡ lịch'
                self.save()
                return
            # A running export keeps later tasks waiting. They start one after another.
            if self.dispatch('status',{})['running']:return
            try:
                ids=self.dispatch('add',task['args'])['ids']
                # Save before exporting, so a crash cannot start the same task twice.
                task['state']=f'Đã bắt đầu • {len(ids)} video' if ids else 'Bỏ qua • Video đã có'
                self.save()
                if ids:self.dispatch('export',dict(ids=ids))
            except Exception as exc:
                task['state']='Lỗi • '+(str(exc)[:120] if type(exc) is ValueError else 'Không thêm được video.')
                self.save()
