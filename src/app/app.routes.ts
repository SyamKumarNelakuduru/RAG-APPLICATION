import { Routes } from '@angular/router';
import { ChatComponent } from './pages/chat/chat';
import { UploadComponent } from './pages/upload/upload';

export const routes: Routes = [
  { path: '', redirectTo: 'upload', pathMatch: 'full' },
  { path: 'upload', component: UploadComponent },
  { path: 'chat', component: ChatComponent },
];