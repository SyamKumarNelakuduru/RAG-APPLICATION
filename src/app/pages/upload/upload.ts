import { CommonModule } from '@angular/common';
import { Component, inject } from '@angular/core';
import { ApiService } from '../../services/api';

@Component({
  selector: 'app-upload',
  standalone: true,
  imports: [CommonModule],
  templateUrl: './upload.html',
  styleUrl: './upload.css'
})
export class UploadComponent {
  private apiService = inject(ApiService);

  selectedFile: File | null = null;
  uploadMessage: string = '';

  onFileSelected(event: Event) {
    const input = event.target as HTMLInputElement;

    if (input.files && input.files.length > 0) {
      this.selectedFile = input.files[0];
      this.uploadMessage = '';
    }
  }

  uploadFile() {
    if (!this.selectedFile) {
      this.uploadMessage = 'Please select a file first';
      return;
    }

    this.apiService.uploadFile(this.selectedFile).subscribe({
      next: (response: any) => {
        this.uploadMessage = `Success: ${response.filename}`;
      },
      error: () => {
        this.uploadMessage = 'Upload failed';
      }
    });
  }
}